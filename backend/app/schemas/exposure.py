"""Bounded, hypothetical adjustments to a single dated planning snapshot."""
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.forecasting import FORECAST_HORIZON_DAYS
from app.schemas.movements import MAX_QUANTITY
from app.schemas.replenishment import Recommendation, RecommendationBlocker
from app.schemas.sales import BusinessDate


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    demand_change_percent: int = Field(default=0, strict=True, ge=-100, le=100)
    delay_order_id: UUID | None = None
    delay_days: int = Field(default=0, strict=True, ge=0, le=28)
    order_quantity: int | None = Field(default=None, strict=True, ge=1, le=MAX_QUANTITY)
    order_date: BusinessDate | None = None
    supplier_id: UUID | None = None
    base_unit: str | None = Field(default=None, min_length=1, max_length=32)

    @model_validator(mode="after")
    def complete_adjustments(self):
        if bool(self.delay_days) != (self.delay_order_id is not None):
            raise ValueError("Choose one delivery and a positive delay.")
        order = (self.order_quantity, self.order_date, self.supplier_id, self.base_unit)
        if any(x is None for x in order) and any(x is not None for x in order):
            raise ValueError("Supply complete hypothetical order terms.")
        return self


class SimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy_revision: int = Field(strict=True, ge=1, le=2147483647)
    planning_date: BusinessDate
    scenarios: list[Scenario] = Field(min_length=1, max_length=3)


class CoverageDay(BaseModel):
    business_date: date
    expected_sales: str
    cumulative_expected_sales: str
    confirmed_inbound: str
    cumulative_confirmed_inbound: str
    hypothetical_inbound: int
    cumulative_hypothetical_inbound: int
    net_coverage: str
    safety_stock_units: int
    negative: bool
    below_safety_stock: bool
    conditional_after_deficit: bool


class Coverage(BaseModel):
    classification: Literal["negative_coverage", "below_safety_stock", "covered"]
    days: list[CoverageDay] = Field(min_length=FORECAST_HORIZON_DAYS, max_length=FORECAST_HORIZON_DAYS)
    first_negative_date: date | None
    minimum_net_coverage: str
    peak_cumulative_deficit: str
    days_below_safety_stock: int
    ending_net_coverage: str
    excluded_order_ids: list[UUID]
    delayed_delivery_date: date | None
    hypothetical_arrival: date | None
    hypothetical_outside_horizon: bool


class Comparison(BaseModel):
    inputs: Scenario
    projection: Coverage
    minimum_change: str
    deficit_change: str
    ending_change: str
    below_threshold_days_change: int


class Exposure(BaseModel):
    status: Literal["ready", "blocked", "unavailable"]
    evidence: Recommendation
    blockers: list[RecommendationBlocker]
    baseline: Coverage | None
    comparisons: list[Comparison]
    assumptions: str = (
        "Owner-attested physical stock without reservations. Scheduled and hypothetical receipts precede "
        "daily sales by assumption. Expected sales may be constrained. A negative balance models a supply "
        "deficit only. Later coverage is conditional because lost sales and backorders are unresolved. "
        "Hypothetical changes are unsaved and deliveries are not guaranteed."
    )
