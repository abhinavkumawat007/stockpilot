"""Validated customer-domain contracts for read-only forecast readiness."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.forecast_engine import CHALLENGER


HISTORY_DAYS = 28
FORECAST_HORIZON_DAYS = 28
BusinessTimezone = Literal["UTC"]
ReadinessStatus = Literal["ready", "insufficient_data"]
ReasonCode = Literal[
    "sales_history_unavailable", "missing_dates", "incomplete_coverage",
    "unverified_provenance", "unit_mismatch", "invalid_observation",
]
NextAction = Literal["none", "import_verified_sales", "resolve_sales_observations"]
DayCount = Annotated[int, Field(ge=0, le=HISTORY_DAYS)]


class ForecastReadinessParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    forecast_origin: date | None = None

    @field_validator("forecast_origin", mode="before")
    @classmethod
    def iso_business_date(cls, value):
        if value is None or type(value) is date:
            return value
        if isinstance(value, str):
            parsed = date.fromisoformat(value)
            if parsed.isoformat() == value:
                return parsed
        raise ValueError("Use an ISO calendar date.")


Strategy = Literal["ma28", "lightgbm"]


class ForecastParams(ForecastReadinessParams):
    strategy: Strategy = "ma28"
    include_history: Literal["true", "false"] = "false"


class ForecastReadiness(BaseModel):
    product_id: UUID
    forecast_origin: date
    business_timezone: BusinessTimezone = "UTC"
    status: ReadinessStatus
    required_history_days: Literal[28] = HISTORY_DAYS
    forecast_horizon_days: Literal[28] = FORECAST_HORIZON_DAYS
    verified_days: DayCount
    user_attested_days: DayCount
    recorded_verification_days: DayCount
    missing_days: DayCount
    incomplete_days: DayCount
    unverified_days: DayCount
    unit_mismatch_days: DayCount
    invalid_days: DayCount
    coverage_start: date | None
    coverage_end: date | None
    reason_codes: list[ReasonCode]
    next_action: NextAction


class DailyPrediction(BaseModel):
    target_date: date
    horizon_step: int = Field(ge=1, le=28)
    predicted_units: float = Field(ge=0, allow_inf_nan=False)
    base_unit: str


class MovingAverageForecast(BaseModel):
    model_name: Literal["MA(28)"] = "MA(28)"
    model_version: Literal["1"] = "1"
    historical_units_sold: str = Field(pattern=r"^[0-9]+$")
    average_daily_units: float = Field(ge=0, allow_inf_nan=False)
    total_predicted_units: str = Field(pattern=r"^[0-9]+$")
    predictions: list[DailyPrediction] = Field(min_length=28, max_length=28)
    limitation: str = "Expected customer sales assume the trailing daily average continues. Availability and lost sales are unknown."


class ForecastResponse(ForecastReadiness):
    generated_at: AwareDatetime
    historical_observation_count: DayCount
    source_day_counts: dict[Literal["customer_sales_report", "customer_sales_events", "unknown"], DayCount]
    forecast: MovingAverageForecast | None


class HistoricalSale(BaseModel):
    business_date: date
    units_sold: int = Field(ge=0)
    revision: int = Field(ge=1)


class ForecastSnapshot(ForecastResponse):
    history: list[HistoricalSale] = Field(max_length=HISTORY_DAYS)


class ChallengerUnavailable(BaseModel):
    status: Literal["unavailable"] = "unavailable"
    requested_strategy: Literal["lightgbm"] = "lightgbm"
    model_id: str = CHALLENGER.identifier
    model_version: str = CHALLENGER.version
    strategy_used: None = None
    forecast: None = None
    reason_codes: tuple[str, ...] = ("research_only", "customer_identity_incompatible", "customer_validation_pending")
    readiness: ForecastReadiness
