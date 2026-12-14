import hashlib
import json
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.orm import Session

from app.models import InventoryBalance, Product, StockMovement
from app.schemas.catalog import Page
from app.schemas.movements import (
    MAX_QUANTITY, MovementCreate, MovementHistoryItem, MovementListParams, MovementPosted, OpeningStock,
)
from app.services.catalog import lock_product
from app.services.workspace import resolve_workspace


def post_movement(
    db: Session, subject: UUID, product_id: UUID, data: OpeningStock | MovementCreate,
) -> MovementPosted:
    opening = isinstance(data, OpeningStock)
    kind = "opened" if opening else data.movement_type
    delta = data.quantity if opening else data.quantity_delta
    canonical = data.model_dump(mode="json", exclude={"idempotency_key"})
    digest = hashlib.sha256(json.dumps([str(product_id), kind, canonical], sort_keys=True).encode()).hexdigest()

    with db.begin():
        workspace_id = resolve_workspace(db, subject, commit=False).id
        # Same key serializes even when concurrent requests name different products.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:scope, 0))"),
                   {"scope": f"stock-movement:{workspace_id}:{data.idempotency_key}"})
        prior = db.scalar(select(StockMovement).where(
            StockMovement.workspace_id == workspace_id, StockMovement.idempotency_key == data.idempotency_key,
        ))
        if prior is not None:
            if prior.request_hash != digest:
                raise HTTPException(409, "This posting key was already used for a different movement.")
            return MovementPosted.model_validate(prior)

        product = lock_product(db, workspace_id, product_id)
        if not product.is_active:
            raise HTTPException(409, "Archived products cannot receive stock movements.")
        if data.base_unit is not None and data.base_unit != product.base_unit:
            raise HTTPException(409, "The product base unit changed. Reopen the stock form.")

        balance = db.get(InventoryBalance, (workspace_id, product_id), with_for_update=True)
        if opening:
            if balance is not None:
                raise HTTPException(409, "Opening stock has already been established.")
            # An orphaned ledger requires reconciliation before opening a new projection.
            prior_history = select(StockMovement).where(
                StockMovement.workspace_id == workspace_id, StockMovement.product_id == product_id,
            ).exists()
            if db.scalar(select(prior_history)):
                raise HTTPException(409, "Existing stock history needs reconciliation before opening stock.")
            on_hand = delta
            db.add(InventoryBalance(workspace_id=workspace_id, product_id=product_id, on_hand=on_hand))
        else:
            if balance is None:
                raise HTTPException(409, "Initialize stock before recording a movement.")
            on_hand = balance.on_hand + delta
            if on_hand < 0:
                raise HTTPException(409, "Insufficient stock for this movement.")
            if on_hand > MAX_QUANTITY:
                raise HTTPException(409, "This movement exceeds the maximum stock quantity.")
            balance.on_hand = on_hand

        posted_at = db.scalar(select(func.clock_timestamp()))
        if data.occurred_at is not None and data.occurred_at > posted_at:
            raise HTTPException(422, "Occurrence time cannot be in the future.")
        movement = StockMovement(
            workspace_id=workspace_id, product_id=product_id, movement_type=kind, quantity_delta=delta,
            actor_subject=subject, transaction_reference=data.transaction_reference, reason=data.reason,
            occurred_at=data.occurred_at or posted_at, created_at=posted_at,
            idempotency_key=data.idempotency_key, request_hash=digest, on_hand_after=on_hand,
        )
        db.add(movement)
        db.flush()
        return MovementPosted.model_validate(movement)


def history_query(workspace_id: UUID):
    return select(
        StockMovement.id, StockMovement.product_id, StockMovement.movement_type, StockMovement.quantity_delta,
        StockMovement.on_hand_after, StockMovement.transaction_reference, StockMovement.reason,
        StockMovement.actor_subject, StockMovement.occurred_at, StockMovement.created_at,
        Product.name.label("product_name"), Product.sku, Product.base_unit,
    ).join(Product, and_(
        StockMovement.workspace_id == Product.workspace_id, StockMovement.product_id == Product.id,
    )).where(StockMovement.workspace_id == workspace_id)


def list_movements(
    db: Session, workspace_id: UUID, params: MovementListParams, product_id: UUID | None = None,
) -> Page[MovementHistoryItem]:
    if product_id is not None and db.scalar(select(Product.id).where(
        Product.workspace_id == workspace_id, Product.id == product_id,
    )) is None:
        raise HTTPException(404, "Product not found.")
    query = history_query(workspace_id)
    if product_id is not None or params.product_id is not None:
        query = query.where(StockMovement.product_id == (product_id or params.product_id))
    if params.movement_type is not None:
        query = query.where(StockMovement.movement_type == params.movement_type)
    if params.from_at is not None:
        query = query.where(StockMovement.occurred_at >= params.from_at)
    if params.before_at is not None:
        query = query.where(StockMovement.occurred_at < params.before_at)
    if params.q:
        query = query.where(or_(Product.name.icontains(params.q, autoescape=True),
                                Product.sku.icontains(params.q, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(StockMovement.occurred_at.desc(), StockMovement.id.desc())
                      .offset(params.offset).limit(params.page_size)).mappings()
    return Page[MovementHistoryItem](
        items=[MovementHistoryItem.model_validate(row) for row in rows],
        page=params.page, page_size=params.page_size, total=total or 0,
    )


def get_movement(db: Session, workspace_id: UUID, movement_id: UUID) -> MovementHistoryItem:
    row = db.execute(history_query(workspace_id).where(StockMovement.id == movement_id)).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "Stock movement not found.")
    return MovementHistoryItem.model_validate(row)
