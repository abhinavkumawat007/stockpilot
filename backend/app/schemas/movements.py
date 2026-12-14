from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from app.schemas.catalog import BaseUnit, ListParams, UtcTimestamp

MAX_QUANTITY = 9_007_199_254_740_991
MovementType = Literal["opened", "received", "shipped", "adjusted"]


def trim_text(value):
    return value.strip() if isinstance(value, str) else value


def require_iso_time(value):
    if isinstance(value, str) and "T" in value:
        return value
    raise ValueError("Use an ISO timestamp with an explicit offset")


def utc(value: datetime) -> datetime:
    try:
        return value.astimezone(UTC)
    except OverflowError as exc:
        raise ValueError("Timestamp is outside the supported UTC range") from exc


StockTime = Annotated[AwareDatetime, BeforeValidator(require_iso_time)]
Reason = Annotated[str, Field(min_length=8, max_length=1000, pattern=r"^[^\x00]*$"), BeforeValidator(trim_text)]


class Posting(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: UUID
    base_unit: BaseUnit | None = None
    transaction_reference: Annotated[
        str, Field(min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_text)
    ] | None = None
    occurred_at: StockTime | None = None

    @field_validator("occurred_at")
    @classmethod
    def normalize_time(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None


class OpeningStock(Posting):
    quantity: Annotated[int, Field(strict=True, ge=0, le=MAX_QUANTITY)]
    reason: Reason


class MovementCreate(Posting):
    movement_type: Literal["received", "shipped", "adjusted"]
    quantity_delta: Annotated[int, Field(strict=True, ge=-MAX_QUANTITY, le=MAX_QUANTITY)]
    reason: Annotated[str, Field(min_length=1, max_length=1000, pattern=r"^[^\x00]*$"), BeforeValidator(trim_text)] | None = None

    @model_validator(mode="after")
    def valid_movement(self):
        if (
            self.quantity_delta == 0
            or self.movement_type == "received" and self.quantity_delta < 0
            or self.movement_type == "shipped" and self.quantity_delta > 0
        ):
            raise ValueError("Quantity sign must match the movement type")
        if self.movement_type == "adjusted" and len(self.reason or "") < 8:
            raise ValueError("Provide a reason for the correction")
        return self


class MovementListParams(ListParams):
    product_id: UUID | None = None
    movement_type: MovementType | None = None
    from_at: StockTime | None = None
    before_at: StockTime | None = None

    @model_validator(mode="after")
    def ordered_range(self):
        if self.from_at is not None:
            self.from_at = utc(self.from_at)
        if self.before_at is not None:
            self.before_at = utc(self.before_at)
        if self.from_at is not None and self.before_at is not None and self.from_at >= self.before_at:
            raise ValueError("The exclusive end must be after the start")
        return self


class MovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    movement_type: MovementType
    quantity_delta: int
    on_hand_after: int | None
    transaction_reference: str | None
    reason: str | None
    actor_subject: UUID | None
    occurred_at: UtcTimestamp
    created_at: UtcTimestamp


class MovementHistoryItem(MovementRead):
    product_name: str
    sku: str
    base_unit: str


class MovementPosted(MovementRead):
    on_hand_after: int
