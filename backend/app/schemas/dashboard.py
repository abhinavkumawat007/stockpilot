from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.catalog import UtcTimestamp, WorkspaceRead

Count = Annotated[int, Field(ge=0, le=9007199254740991)]
Availability = Literal["ready", "partial", "unavailable"]


class StockUnit(BaseModel):
    base_unit: str
    products: Count
    known_products: Count
    # PostgreSQL sums bigint into numeric. Encode the result without JS integer rounding.
    on_hand: Annotated[str, Field(pattern=r"^\d+$")] | None


class HealthCounts(BaseModel):
    healthy: Count
    low: Count
    out: Count
    unknown: Count


class OverviewMovement(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str
    sku: str
    base_unit: str
    movement_type: Literal["opened", "received", "shipped", "adjusted"]
    quantity_delta: Annotated[int, Field(ge=-9007199254740991, le=9007199254740991)]
    occurred_at: UtcTimestamp
    transaction_reference: str | None
    reason: str | None
    purchase_receipt_id: UUID | None
    purchase_receipt_reference: str | None
    purchase_order_reference: str | None


class OverviewAvailability(BaseModel):
    products: Availability
    stock: Availability
    low_stock: Availability
    open_orders: Availability
    health: Availability
    recent_activity: Availability


class DashboardOverview(BaseModel):
    workspace: WorkspaceRead
    snapshot_at: UtcTimestamp
    active_products: Count
    known_balances: Count
    missing_balances: Count
    stock_by_unit: list[StockUnit]
    low_stock: Count
    open_orders: Count
    health: HealthCounts
    recent_movements: Annotated[list[OverviewMovement], Field(max_length=5)]
    availability: OverviewAvailability
    historical_comparisons_available: Literal[False] = False
