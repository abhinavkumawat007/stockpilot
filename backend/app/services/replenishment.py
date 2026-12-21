"""Assess one product in a fresh request session, without provisioning a workspace."""
from datetime import UTC, date, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, select, text
from sqlalchemy.orm import Session

from app.models import (InventoryBalance, Product, PurchaseOrder, PurchaseOrderItem,
                        PurchaseReceiptItem, Supplier, SupplierProduct, Workspace)
from app.schemas.replenishment import Blocker, Inbound, PlanningReadiness, SupplierTerms
from app.services.forecasting import completed_origin, evaluate_readiness, read_window

MAX_SUPPLIERS = 50
MAX_LINES = 500


def supplier_terms(db: Session, workspace: UUID, product: UUID) -> list[SupplierTerms]:
    terms = SupplierProduct
    rows = db.execute(
        select(terms, Supplier.is_active)
        .join(Supplier, and_(Supplier.workspace_id == terms.workspace_id, Supplier.id == terms.supplier_id))
        .where(terms.workspace_id == workspace, terms.product_id == product)
        .order_by(terms.supplier_id).limit(MAX_SUPPLIERS + 1)
    )
    result = []
    for row, active in rows:
        days = row.lead_time_days
        result.append(SupplierTerms(
            supplier_id=row.supplier_id, active=active, lead_time_days=days,
            lead_time_status="missing" if days is None else "configured" if 0 <= days <= 3650 else "invalid",
            minimum_order_quantity=row.minimum_order_quantity, terms_updated_at=row.updated_at,
        ))
    return result


def inbound_supply(db: Session, workspace: UUID, product: UUID, unit: str, today: date) -> Inbound:
    line, order, receipt = PurchaseOrderItem, PurchaseOrder, PurchaseReceiptItem
    # Aggregate receipts before joining so multiple deliveries never multiply ordered quantities.
    lines = (select(line.id, line.base_unit, line.ordered_quantity, line.received_quantity,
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
    result = Inbound(confirmed_units=None, undated_lines=None, overdue_lines=None, issues=[])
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
            total += remaining
            if row.expected_delivery_date is None:
                undated += 1
            elif row.expected_delivery_date < today:
                overdue += 1
    if result.issues:
        result.issues = sorted(set(result.issues))
        return result
    return Inbound(confirmed_units=str(total), undated_lines=undated, overdue_lines=overdue, issues=[])


def get_readiness(db: Session, subject: UUID, product_id: UUID) -> PlanningReadiness:
    # Must precede the first SELECT. PostgreSQL drops transaction settings on session close.
    db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    product = db.execute(
        select(Product.workspace_id, Product.is_active, Product.base_unit, InventoryBalance.on_hand)
        .join(Workspace, Workspace.id == Product.workspace_id)
        .outerjoin(InventoryBalance, and_(InventoryBalance.workspace_id == Product.workspace_id,
                                        InventoryBalance.product_id == Product.id))
        .where(Workspace.owner_subject == subject, Product.id == product_id)
    ).one_or_none()
    if product is None:
        raise HTTPException(404, "Product not found.")
    now = datetime.now(UTC)
    origin = completed_origin(None, now)
    unit, history = read_window(db, subject, product_id, origin)
    forecast = evaluate_readiness(product_id, unit, origin, history, now)
    inbound = inbound_supply(db, product.workspace_id, product_id, unit, now.date())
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
    if len(terms) > MAX_SUPPLIERS:
        reasons.append("supplier_limit")
        terms = []  # Never offer a partial candidate set.
    else:
        active = [term for term in terms if term.active]
        if not active:
            reasons.append("supplier_inactive" if terms else "supplier_missing")
        if len(active) > 1:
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
    reasons.extend(["reservations_untracked", "policy_incomplete"])
    return PlanningReadiness(product_id=product_id, business_date_utc=now.date(), base_unit=unit,
                             on_hand=product.on_hand, inbound=inbound, suppliers=terms,
                             forecast_readiness=forecast, reason_codes=reasons)
