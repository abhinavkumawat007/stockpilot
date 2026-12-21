"""Read-only evidence for planning. No ordering decision or inferred commitments."""
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.forecasting import ForecastReadiness


class ReadinessParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: UUID


class SupplierTerms(BaseModel):
    supplier_id: UUID
    active: bool
    lead_time_days: int | None
    lead_time_source: Literal["supplier_product"] = "supplier_product"
    lead_time_status: Literal["configured", "missing", "invalid"]
    minimum_order_quantity: int
    terms_updated_at: AwareDatetime


class Inbound(BaseModel):
    # Sums across individually safe quantities can exceed JS safe-integer precision.
    confirmed_units: str | None = Field(pattern=r"^[0-9]+$")
    undated_lines: int | None
    overdue_lines: int | None
    issues: list[Literal["line_limit", "unit_mismatch", "receipt_mismatch", "invalid_order_state"]]


Blocker = Literal[
    "product_archived", "unsupported_unit", "unknown_stock", "insufficient_sales_history",
    "supplier_limit", "supplier_missing", "supplier_inactive", "supplier_choice_required",
    "lead_time_missing", "lead_time_invalid", "unavailable_supply_data", "delivery_date_missing",
    "delivery_overdue", "reservations_untracked", "policy_incomplete",
]


class PlanningReadiness(BaseModel):
    product_id: UUID
    business_date_utc: date
    base_unit: str
    on_hand: int | None
    reserved_units: None = None
    available_to_promise: None = None
    inventory_position: None = None
    inbound: Inbound
    suppliers: list[SupplierTerms]
    preferred_supplier_id: None = None
    forecast_readiness: ForecastReadiness
    policy_status: Literal["unconfigured"] = "unconfigured"
    status: Literal["blocked"] = "blocked"
    reason_codes: list[Blocker]
