from collections import defaultdict
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.errors import CatalogConflict
from app.models import Product, PurchaseOrder, PurchaseOrderItem, PurchaseReceipt, PurchaseReceiptItem, Supplier, SupplierProduct
from app.models.inventory import ProductDeletion
from app.schemas.catalog import ListParams, Page
from app.schemas.movements import MovementCreate
from app.schemas.purchasing import OrderDraft, OrderItemRead, OrderList, OrderRead, OrderSummary, ReceiptCreate, ReceiptRead
from app.services import movements
from app.services.catalog import catalog_write
from app.services.suppliers import active_supplier
from app.services.workspace import resolve_workspace


def order_for(db: Session, workspace: UUID, identifier: UUID, *, lock: bool = False) -> PurchaseOrder:
    query = select(PurchaseOrder).where(PurchaseOrder.workspace_id == workspace, PurchaseOrder.id == identifier)
    order = db.scalar(query.with_for_update() if lock else query)
    if order is None:
        raise HTTPException(404, "Purchase order not found.")
    return order


def draft_only(order: PurchaseOrder) -> None:
    if order.status != "draft":
        raise HTTPException(409, "Only draft purchase orders can be changed or submitted.")


def locked_products(db: Session, workspace: UUID, identifiers: set[UUID]) -> dict[UUID, Product]:
    # Acquire product locks in the same order for every multi-product write.
    rows = db.scalars(select(Product).where(Product.workspace_id == workspace, Product.id.in_(identifiers))
                      .order_by(Product.id).with_for_update())
    products = {row.id: row for row in rows}
    if products.keys() != identifiers:
        raise HTTPException(404, "Product not found.")
    if any(not product.is_active for product in products.values()):
        inactive_ids = [product.id for product in products.values() if not product.is_active]
        has_deleted = db.scalar(select(select(ProductDeletion).where(
            ProductDeletion.workspace_id == workspace,
            ProductDeletion.product_id.in_(inactive_ids),
        ).exists()))
        if has_deleted:
            raise CatalogConflict(
                "Deleted products cannot be used for purchasing or receiving.",
                code="product_deleted",
            )
        raise HTTPException(409, "Archived products cannot be used for purchasing or receiving.")
    return products


def locked_items(db: Session, order: PurchaseOrder) -> list[PurchaseOrderItem]:
    return list(db.scalars(
        select(PurchaseOrderItem).where(PurchaseOrderItem.workspace_id == order.workspace_id,
                                        PurchaseOrderItem.order_id == order.id)
        .order_by(PurchaseOrderItem.product_id).with_for_update()
    ))


def summary_query(workspace: UUID):
    total = select(func.sum(PurchaseOrderItem.unit_cost * PurchaseOrderItem.ordered_quantity)).where(
        PurchaseOrderItem.workspace_id == PurchaseOrder.workspace_id, PurchaseOrderItem.order_id == PurchaseOrder.id,
    ).correlate(PurchaseOrder).scalar_subquery()
    return select(
        *PurchaseOrder.__table__.c, Supplier.name.label("supplier_name"),
        func.coalesce(total, Decimal("0.0000")).label("total_cost"),
    ).join(Supplier, and_(Supplier.workspace_id == PurchaseOrder.workspace_id, Supplier.id == PurchaseOrder.supplier_id)
           ).where(PurchaseOrder.workspace_id == workspace)


def list_orders(db: Session, workspace: UUID, params: OrderList) -> Page[OrderSummary]:
    query = summary_query(workspace)
    if params.q:
        query = query.where(PurchaseOrder.reference.icontains(params.q, autoescape=True)
                            | Supplier.name.icontains(params.q, autoescape=True))
    if params.status is not None:
        query = query.where(PurchaseOrder.status == params.status)
    if params.supplier_id is not None:
        query = query.where(PurchaseOrder.supplier_id == params.supplier_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(PurchaseOrder.created_at.desc(), PurchaseOrder.id.desc())
                      .offset(params.offset).limit(params.page_size)).mappings()
    return Page[OrderSummary](items=[OrderSummary.model_validate(row) for row in rows],
                               page=params.page, page_size=params.page_size, total=total or 0)


def get_order(db: Session, workspace: UUID, identifier: UUID) -> OrderRead:
    # Materialize the single header so the exact total is calculated once,
    # before joining up to 50 order lines.
    summary = summary_query(workspace).where(PurchaseOrder.id == identifier).cte("order_summary").prefix_with("MATERIALIZED")
    line = PurchaseOrderItem
    items = select(
        *line.__table__.c, Product.name.label("product_name"), Product.sku,
        (line.ordered_quantity - line.received_quantity - line.cancelled_quantity).label("outstanding_quantity"),
        (line.ordered_quantity * line.unit_cost).label("line_total"),
    ).join(Product, and_(Product.workspace_id == line.workspace_id, Product.id == line.product_id)
           ).where(line.workspace_id == workspace, line.order_id == identifier).subquery()
    # Header, exact cost total and line quantities must come from one statement snapshot.
    rows = db.execute(select(*summary.c, *(column.label(f"item_{column.key}") for column in items.c)).outerjoin(items, and_(
        items.c.workspace_id == summary.c.workspace_id, items.c.order_id == summary.c.id,
    )).order_by(items.c.sku, items.c.id)).mappings().all()
    if not rows:
        raise HTTPException(404, "Purchase order not found.")
    return OrderRead.model_validate({
        **{column.key: rows[0][column.key] for column in summary.c},
        "items": [OrderItemRead.model_validate({column.key: row[f"item_{column.key}"] for column in items.c})
                  for row in rows if row["item_id"] is not None],
    })


def save_draft(
    db: Session, workspace: UUID, actor: UUID, data: OrderDraft, identifier: UUID | None = None,
) -> OrderRead:
    with catalog_write(db):
        values = data.model_dump(exclude={"items"})
        if identifier is None:
            order = PurchaseOrder(workspace_id=workspace, actor_subject=actor, **values)
            previous_lines = []
        else:
            order = order_for(db, workspace, identifier, lock=True)
            draft_only(order)
            previous_lines = locked_items(db, order)
        active_supplier(db, workspace, data.supplier_id)
        products = locked_products(db, workspace, {line.product_id for line in data.items})
        if identifier is None:
            db.add(order)
        else:
            for name, value in values.items():
                setattr(order, name, value)
            for line in previous_lines:
                db.delete(line)
        db.flush()
        for line in data.items:
            db.add(PurchaseOrderItem(workspace_id=workspace, order_id=order.id, product_id=line.product_id,
                                     base_unit=products[line.product_id].base_unit,
                                     ordered_quantity=line.ordered_quantity, unit_cost=Decimal(line.unit_cost)))
        db.flush()
        return get_order(db, workspace, order.id)


def submit_order(db: Session, workspace: UUID, actor: UUID, identifier: UUID) -> OrderRead:
    with catalog_write(db):
        order = order_for(db, workspace, identifier, lock=True)
        draft_only(order)
        lines = locked_items(db, order)
        active_supplier(db, workspace, order.supplier_id)
        identifiers = {line.product_id for line in lines}
        locked_products(db, workspace, identifiers)
        minimums = dict(db.execute(select(SupplierProduct.product_id, SupplierProduct.minimum_order_quantity)
                                  .where(SupplierProduct.workspace_id == workspace,
                                         SupplierProduct.supplier_id == order.supplier_id,
                                         SupplierProduct.product_id.in_(identifiers))).all())
        if any(line.ordered_quantity < minimums.get(line.product_id, 1) for line in lines):
            raise HTTPException(409, "An order line is below the supplier minimum quantity.")
        submitted_at = db.scalar(select(func.clock_timestamp()))
        order.status = "ordered"
        order.submitted_by = actor
        order.submitted_at = submitted_at
        db.flush()
        return get_order(db, workspace, identifier)


def cancel_order(db: Session, workspace: UUID, actor: UUID, identifier: UUID) -> OrderRead:
    with catalog_write(db):
        order = order_for(db, workspace, identifier, lock=True)
        if order.status not in ("draft", "ordered", "partially_received"):
            raise HTTPException(409, "This purchase order has no outstanding quantities to cancel.")
        cancelled_at = db.scalar(select(func.clock_timestamp()))
        for line in locked_items(db, order):
            line.cancelled_quantity = line.ordered_quantity - line.received_quantity
        order.status = "cancelled"
        order.cancelled_by = actor
        order.cancelled_at = cancelled_at
        db.flush()
        return get_order(db, workspace, identifier)


def receipt_reads(db: Session, workspace: UUID, receipts: list[PurchaseReceipt]) -> list[ReceiptRead]:
    identifiers = [receipt.id for receipt in receipts]
    rows = db.scalars(select(PurchaseReceiptItem).where(PurchaseReceiptItem.workspace_id == workspace,
                                                       PurchaseReceiptItem.receipt_id.in_(identifiers))
                      .order_by(PurchaseReceiptItem.order_item_id))
    grouped = defaultdict(list)
    for line in rows:
        grouped[line.receipt_id].append(line)
    return [ReceiptRead.model_validate({
        "id": row.id, "order_id": row.order_id, "reference": row.reference, "notes": row.notes,
        "created_at": row.created_at, "actor_subject": row.actor_subject, "order_status_after": row.order_status_after,
        "items": grouped[row.id],
    }) for row in receipts]


def list_receipts(db: Session, workspace: UUID, identifier: UUID, params: ListParams) -> Page[ReceiptRead]:
    order_for(db, workspace, identifier)
    query = select(PurchaseReceipt).where(PurchaseReceipt.workspace_id == workspace, PurchaseReceipt.order_id == identifier)
    if params.q:
        query = query.where(PurchaseReceipt.reference.icontains(params.q, autoescape=True))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = list(db.scalars(query.order_by(PurchaseReceipt.created_at.desc(), PurchaseReceipt.id.desc())
                          .offset(params.offset).limit(params.page_size)))
    return Page[ReceiptRead](items=receipt_reads(db, workspace, rows), page=params.page,
                              page_size=params.page_size, total=total or 0)


def receive_order(db: Session, actor: UUID, identifier: UUID, data: ReceiptCreate) -> ReceiptRead:
    canonical = data.model_dump(mode="json", exclude={"idempotency_key"})
    canonical["items"].sort(key=lambda item: item["order_item_id"])
    digest = movements.request_fingerprint(identifier, "receipt", canonical)
    with db.begin():
        workspace = resolve_workspace(db, actor, commit=False).id
        movements.lock_posting_key(db, workspace, "purchase-receipt", data.idempotency_key)
        existing = db.scalar(select(PurchaseReceipt).where(
            PurchaseReceipt.workspace_id == workspace, PurchaseReceipt.idempotency_key == data.idempotency_key,
        ))
        if existing is not None:
            if existing.request_hash != digest:
                raise HTTPException(409, "This receipt key was already used for a different delivery.")
            return receipt_reads(db, workspace, [existing])[0]

        order = order_for(db, workspace, identifier, lock=True)
        if order.status not in ("ordered", "partially_received"):
            raise HTTPException(409, "Only open, submitted orders can receive deliveries.")
        lines = locked_items(db, order)
        quantities = {item.order_item_id: item.quantity for item in data.items}
        if not quantities.keys() <= {line.id for line in lines}:
            raise HTTPException(404, "Purchase order item not found.")
        selected = [line for line in lines if line.id in quantities]
        if any(quantities[line.id] > line.ordered_quantity - line.received_quantity - line.cancelled_quantity
               for line in selected):
            raise HTTPException(409, "Delivery exceeds the outstanding order quantity.")
        products = locked_products(db, workspace, {line.product_id for line in selected})
        completed = all(line.received_quantity + quantities.get(line.id, 0) == line.ordered_quantity for line in lines)
        status_after = "received" if completed else "partially_received"
        receipt = PurchaseReceipt(
            workspace_id=workspace, order_id=identifier, actor_subject=actor, idempotency_key=data.idempotency_key,
            request_hash=digest, order_status_after=status_after, reference=data.reference, notes=data.notes,
            created_at=db.scalar(select(func.clock_timestamp())),
        )
        db.add(receipt)
        db.flush()
        for line in selected:
            quantity = quantities[line.id]
            # The receipt owns retry semantics. Each linked movement gets an internal unique key.
            posting = MovementCreate(
                idempotency_key=uuid4(), base_unit=line.base_unit, movement_type="received", quantity_delta=quantity,
                transaction_reference=data.reference or order.reference, reason=f"Purchase order {order.reference}",
            )
            movement = movements.append_locked_movement(
                db, products[line.product_id], actor, posting, movements.movement_fingerprint(line.product_id, posting),
            )
            line.received_quantity += quantity
            db.add(PurchaseReceiptItem(receipt_id=receipt.id, order_item_id=line.id, workspace_id=workspace,
                                       order_id=identifier, product_id=line.product_id, quantity=quantity,
                                       movement_id=movement.id))
        order.status = status_after
        db.flush()
        return receipt_reads(db, workspace, [receipt])[0]
