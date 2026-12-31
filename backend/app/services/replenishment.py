"""Assess one product in a fresh request session, without provisioning a workspace."""
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models import (DailySalesObservation, InventoryBalance, Product, PurchaseOrder, PurchaseOrderItem,
                        PurchaseReceiptItem, Supplier, SupplierProduct, Workspace)
from app.schemas.replenishment import Blocker, Inbound, InboundLine, PlanningReadiness, PolicyRead, Schedule, SupplierTerms
from app.services.planning_policy import begin_snapshot, calendar_delivery_date, latest, owned_product
from app.services.forecasting import completed_origin, evaluate_readiness, read_window

MAX_SUPPLIERS = 50
MAX_LINES = 500


def supplier_terms(db: Session, workspace: UUID, product: UUID) -> list[SupplierTerms]:
    terms = SupplierProduct
    rows = db.execute(
        select(terms, Supplier.is_active, Supplier.name)
        .join(Supplier, and_(Supplier.workspace_id == terms.workspace_id, Supplier.id == terms.supplier_id))
        .where(terms.workspace_id == workspace, terms.product_id == product)
        .order_by(terms.supplier_id).limit(MAX_SUPPLIERS + 1)
    )
    result = []
    for row, active, name in rows:
        days = row.lead_time_days
        result.append(SupplierTerms(
            supplier_id=row.supplier_id, supplier_name=name, active=active, lead_time_days=days,
            lead_time_status="missing" if days is None else "configured" if 0 <= days <= 3650 else "invalid",
            minimum_order_quantity=row.minimum_order_quantity, terms_updated_at=row.updated_at,
        ))
    return result


def inbound_supply(db: Session, workspace: UUID, product: UUID, unit: str, today: date) -> Schedule:
    line, order, receipt = PurchaseOrderItem, PurchaseOrder, PurchaseReceiptItem
    # Aggregate receipts before joining so multiple deliveries never multiply ordered quantities.
    lines = (select(line.id, line.order_id, order.supplier_id, line.base_unit, line.ordered_quantity, line.received_quantity,
                    line.cancelled_quantity, order.status, order.expected_delivery_date)
             .join(order, and_(order.workspace_id == line.workspace_id, order.id == line.order_id))
             .where(line.workspace_id == workspace, line.product_id == product,
                    order.status.in_(("ordered", "partially_received")))
             .order_by(line.id).limit(MAX_LINES + 1).cte("open_lines"))
    receipts = (select(receipt.order_item_id, func.sum(receipt.quantity).label("posted"))
                .join(lines, lines.c.id == receipt.order_item_id)
                .where(receipt.workspace_id == workspace, receipt.product_id == product)
                .group_by(receipt.order_item_id).subquery())
    rows = db.execute(select(lines, receipts.c.posted).outerjoin(
        receipts, receipts.c.order_item_id == lines.c.id)).all()
    result = Schedule(product_id=product, business_date_utc=today, base_unit=unit, lines=[],
                      confirmed_units=None, undated_lines=None, overdue_lines=None, issues=[])
    if len(rows) > MAX_LINES:
        result.issues.append("line_limit")
        return result
    total = undated = overdue = 0
    for row in rows:
        remaining = row.ordered_quantity - row.received_quantity - row.cancelled_quantity
        if row.base_unit != unit:
            result.issues.append("unit_mismatch")
        if row.received_quantity != (row.posted or 0):
            result.issues.append("receipt_mismatch")
        if remaining < 0 or row.cancelled_quantity or (row.status == "ordered" and row.received_quantity):
            result.issues.append("invalid_order_state")
        if remaining > 0:
            result.lines.append(InboundLine(
                order_id=row.order_id, supplier_id=row.supplier_id, status=row.status, base_unit=row.base_unit,
                ordered_quantity=row.ordered_quantity, received_quantity=row.received_quantity,
                cancelled_quantity=row.cancelled_quantity, outstanding_quantity=remaining,
                expected_delivery_date=row.expected_delivery_date,
                delivery_status="unknown" if row.expected_delivery_date is None else
                "overdue" if row.expected_delivery_date < today else "scheduled",
            ))
            total += remaining
            if row.expected_delivery_date is None:
                undated += 1
            elif row.expected_delivery_date < today:
                overdue += 1
    if result.issues:
        result.lines.clear()
        result.issues = sorted(set(result.issues))
        return result
    result.lines.sort(key=lambda item: (item.expected_delivery_date is None, item.expected_delivery_date, item.order_id))
    result.confirmed_units = str(total)
    result.undated_lines = undated
    result.overdue_lines = overdue
    return result


def get_schedule(db: Session, subject: UUID, product_id: UUID) -> Schedule:
    begin_snapshot(db)
    product = owned_product(db, subject, product_id)
    return inbound_supply(db, product.workspace_id, product.id, product.base_unit, datetime.now(UTC).date())


@dataclass(frozen=True)
class PlanningEvidence:
    readiness: PlanningReadiness
    policy: PolicyRead | None
    schedule: Schedule
    history: list[DailySalesObservation]


def get_readiness(db: Session, subject: UUID, product_id: UUID) -> PlanningReadiness:
    return collect_evidence(db, subject, product_id).readiness


def collect_evidence(db: Session, subject: UUID, product_id: UUID) -> PlanningEvidence:
    begin_snapshot(db)
    product = db.execute(
        select(Product.workspace_id, Product.is_active, Product.base_unit, InventoryBalance.on_hand)
        .join(Workspace, Workspace.id == Product.workspace_id)
        .outerjoin(InventoryBalance, and_(InventoryBalance.workspace_id == Product.workspace_id,
                                        InventoryBalance.product_id == Product.id))
        .where(Workspace.owner_subject == subject, Product.id == product_id, Product.in_catalog())
    ).one_or_none()
    if product is None:
        raise HTTPException(404, "Product not found.")
    now = datetime.now(UTC)
    origin = completed_origin(None, now)
    unit, history = read_window(db, subject, product_id, origin)
    forecast = evaluate_readiness(product_id, unit, origin, history, now)
    schedule = inbound_supply(db, product.workspace_id, product_id, unit, now.date())
    inbound = Inbound.model_validate(schedule.model_dump(include=set(Inbound.model_fields)))
    policy = latest(db, product.workspace_id, product_id)
    terms = supplier_terms(db, product.workspace_id, product_id)
    reasons: list[Blocker] = []
    if not product.is_active:
        reasons.append("product_archived")
    if not unit.strip() or "unit_mismatch" in inbound.issues or forecast.unit_mismatch_days:
        reasons.append("unsupported_unit")
    if product.on_hand is None:
        reasons.append("unknown_stock")
    if forecast.status != "ready":
        reasons.append("insufficient_sales_history")
    estimated = None
    if len(terms) > MAX_SUPPLIERS:
        reasons.append("supplier_limit")
        terms = []  # Never offer a partial candidate set.
    else:
        active = [term for term in terms if term.active]
        if not active:
            reasons.append("supplier_inactive" if terms else "supplier_missing")
        if policy:
            selected = next((term for term in terms if term.supplier_id == policy.supplier_id), None)
            if not selected:
                reasons.extend(["supplier_unlinked", "order_constraints_missing"])
            elif not selected.active and "supplier_inactive" not in reasons:
                reasons.append("supplier_inactive")
            if selected and (selected.terms_updated_at != policy.terms_updated_at
                             or selected.lead_time_days != policy.lead_time_days
                             or selected.minimum_order_quantity != policy.minimum_order_quantity):
                reasons.append("terms_changed")
            active = [selected] if selected and selected.active else []
        elif len(active) > 1:
            reasons.append("supplier_choice_required")
        if any(term.lead_time_status == "missing" for term in active):
            reasons.append("lead_time_missing")
        if any(term.lead_time_status == "invalid" for term in active):
            reasons.append("lead_time_invalid")
    if inbound.issues:
        reasons.append("unavailable_supply_data")
    if inbound.undated_lines:
        reasons.append("delivery_date_missing")
    if inbound.overdue_lines:
        reasons.append("delivery_overdue")
    policy_status = "unconfigured"
    basis = None
    if policy is None:
        reasons.extend(["reservations_untracked", "policy_incomplete"])
    else:
        if policy.base_unit != unit and "unsupported_unit" not in reasons:
            reasons.append("unsupported_unit")
        stale = policy.base_unit != unit or any(code in reasons for code in (
            "supplier_limit", "supplier_inactive", "supplier_unlinked", "terms_changed", "product_archived"))
        policy_status = "stale" if stale else "approved"
        if policy.lead_time_basis == "business_days":
            reasons.append("business_calendar_unavailable")
        elif not stale:
            estimated = calendar_delivery_date(now.date(), policy.lead_time_days)
        if policy.reservation_mode == "strict":
            reasons.append("reservations_untracked")
        elif not stale:
            basis = "owner_attested_on_hand"
    assessment = PlanningReadiness(
        product_id=product_id, business_date_utc=now.date(), base_unit=unit,
        on_hand=product.on_hand, inbound=inbound, suppliers=terms,
        forecast_readiness=forecast, reason_codes=reasons, policy_status=policy_status,
        preferred_supplier_id=policy.supplier_id if policy else None,
        policy_revision=policy.revision if policy else None, planning_stock_basis=basis,
        estimated_delivery_date=estimated, status="blocked" if reasons else "ready",
    )
    return PlanningEvidence(assessment, PolicyRead.model_validate(policy) if policy else None, schedule, history)
