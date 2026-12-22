"""Owner policy and planning evidence for planning. No ordering decision or inferred commitments."""
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.forecasting import ForecastReadiness
from app.schemas.movements import MAX_QUANTITY


class ReadinessParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: UUID


class SupplierTerms(BaseModel):
    supplier_name: str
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


class InboundLine(BaseModel):
    order_id: UUID
    supplier_id: UUID
    status: Literal["ordered", "partially_received"]
    base_unit: str
    ordered_quantity: int
    received_quantity: int
    cancelled_quantity: int
    outstanding_quantity: int
    expected_delivery_date: date | None
    delivery_status: Literal["scheduled", "overdue", "unknown"]


class Schedule(Inbound):
    product_id: UUID
    business_date_utc: date
    base_unit: str
    lines: list[InboundLine]


class PolicyFields(BaseModel):
    supplier_id: UUID
    base_unit: str = Field(min_length=1, max_length=32)
    terms_updated_at: AwareDatetime
    lead_time_basis: Literal["calendar_days", "business_days"]
    review_days: int = Field(strict=True, ge=1, le=3650)
    safety_stock_units: int = Field(strict=True, ge=0, le=MAX_QUANTITY)
    order_multiple: int = Field(strict=True, ge=1, le=MAX_QUANTITY)
    reservation_mode: Literal["strict", "owner_attests_no_reservations"]


class PolicyWrite(PolicyFields):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(strict=True, ge=0, le=2147483646)
    approved: bool = Field(strict=True)


class PolicyRead(PolicyFields):
    model_config = ConfigDict(from_attributes=True)
    revision: int
    approved_at: AwareDatetime
    approved_by: UUID
    lead_time_days: int
    minimum_order_quantity: int


class PolicyResult(BaseModel):
    product_id: UUID
    policy: PolicyRead | None


Blocker = Literal[
    "product_archived", "unsupported_unit", "unknown_stock", "insufficient_sales_history",
    "supplier_limit", "supplier_missing", "supplier_inactive", "supplier_choice_required",
    "lead_time_missing", "lead_time_invalid", "unavailable_supply_data", "delivery_date_missing",
    "supplier_unlinked", "terms_changed", "business_calendar_unavailable", "order_constraints_missing",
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
    preferred_supplier_id: UUID | None = None
    policy_revision: int | None = None
    planning_stock_basis: Literal["owner_attested_on_hand"] | None = None
    estimated_delivery_date: date | None = None
    forecast_readiness: ForecastReadiness
    policy_status: Literal["unconfigured", "approved", "stale"] = "unconfigured"
    status: Literal["blocked", "ready"] = "blocked"
    reason_codes: list[Blocker]


RecommendationBlocker = Blocker | Literal[
    "forecast_horizon_insufficient", "forecast_unavailable", "delivery_timing_gap", "order_quantity_limit",
]
TimingWarning = Literal["shortfall_before_arrival", "shortfall_from_arrival_day"]


class Calculation(BaseModel):
    # Integer or reduced rational strings preserve repeating expectations and large totals.
    daily_expectation: str
    lead_time_demand: str
    review_period_demand: str
    safety_stock_label: Literal["Owner-configured fixed safety stock"] = "Owner-configured fixed safety stock"
    planning_stock: int
    reorder_point: str
    below_reorder_point: bool
    order_up_to_target: str
    eligible_inbound: str
    excluded_order_ids: list[UUID]
    raw_gap: str
    minimum_extra_units: str | None
    multiple_extra_units: str | None
    extra_units: str | None
    timing_warnings: list[TimingWarning]
    explanation: str


class Recommendation(BaseModel):
    status: Literal["ready_with_recommendation", "ready_no_order_needed", "blocked", "unavailable"]
    recommended_quantity: int | None
    blockers: list[RecommendationBlocker]
    readiness: PlanningReadiness
    policy: PolicyRead | None
    inbound_lines: list[InboundLine]
    model_name: Literal["MA(28)"] = "MA(28)"
    model_version: str
    protection_days: int | None
    calculation: Calculation | None
