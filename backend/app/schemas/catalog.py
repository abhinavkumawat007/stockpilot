from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, model_validator
from pydantic.json_schema import SkipJsonSchema


def trim_spaces(value):
    return value.strip(" ") if isinstance(value, str) else value


def non_null(value):
    if value is None:
        raise ValueError("This field cannot be null")
    return value


def serialize_utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


CategoryName = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_spaces)]
ProductName = Annotated[str, Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_spaces)]
Sku = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_spaces)]
BaseUnit = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_spaces)]
Description = Annotated[str, Field(max_length=4000, pattern=r"^[^\x00]*$")]
UnitCost = Annotated[str, Field(strict=True, pattern=r"^[0-9]{1,14}(\.[0-9]{1,4})?$")]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
Threshold = Annotated[int, Field(strict=True, ge=0, le=9007199254740991)]
UtcTimestamp = Annotated[datetime, PlainSerializer(serialize_utc, return_type=str, when_used="json")]
Money = Annotated[Decimal, PlainSerializer(lambda value: format(value, "f"), return_type=str, when_used="json")]


class CatalogWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CatalogPatch(CatalogWrite):
    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        return self


class CategoryCreate(CatalogWrite):
    name: CategoryName
    description: Description | None = None


class CategoryPatch(CatalogPatch):
    name: Annotated[CategoryName | SkipJsonSchema[None], BeforeValidator(non_null)] = None
    description: Description | None = None


class ProductDeletionResult(BaseModel):
    outcome: Literal["permanent", "logical"]
    ledger_retained: bool


class ProductDelete(CatalogWrite):
    # Require explicit opt-in from clients that understand permanent-only deletion rules.
    scope: Literal["product_only"]
    # Confirmation must match the stored SKU exactly, including case and spacing.
    sku: str = Field(min_length=1, max_length=80)
    # Deleting a product with no inventory balance row requires explicit acknowledgement.
    acknowledge_unknown_stock: bool = False


class ProductArchive(CatalogWrite):
    # Archiving a product with no inventory balance row requires explicit acknowledgement.
    acknowledge_unknown_stock: bool = False


class ProductCreate(CatalogWrite):
    category_id: UUID
    sku: Sku
    name: ProductName
    description: Description | None = None
    base_unit: BaseUnit
    unit_cost: UnitCost | None = None
    currency: Currency | None = None
    reorder_threshold: Threshold | None = None

    @model_validator(mode="after")
    def require_cost_pair(self):
        if (self.unit_cost is None) != (self.currency is None):
            raise ValueError("Supply both unit cost and currency or neither")
        return self


class ProductPatch(CatalogPatch):
    category_id: Annotated[UUID | SkipJsonSchema[None], BeforeValidator(non_null)] = None
    sku: Annotated[Sku | SkipJsonSchema[None], BeforeValidator(non_null)] = None
    name: Annotated[ProductName | SkipJsonSchema[None], BeforeValidator(non_null)] = None
    description: Description | None = None
    base_unit: Annotated[BaseUnit | SkipJsonSchema[None], BeforeValidator(non_null)] = None
    unit_cost: UnitCost | None = None
    currency: Currency | None = None
    reorder_threshold: Threshold | None = None


class WorkspaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: UtcTimestamp


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    created_at: UtcTimestamp
    updated_at: UtcTimestamp


class ProductRead(BaseModel):
    id: UUID
    category_id: UUID
    category_name: str
    sku: str
    name: str
    description: str | None
    base_unit: str
    unit_cost: Money | None
    currency: str | None
    reorder_threshold: int | None
    is_active: bool
    on_hand: int | None
    created_at: UtcTimestamp
    updated_at: UtcTimestamp


class ListParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: Annotated[str, Field(max_length=160, pattern=r"^[^\x00]*$"), BeforeValidator(trim_spaces)] = ""
    page: int = Field(default=1, ge=1, le=2147483647)
    page_size: int = Field(default=25, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class ProductListParams(ListParams):
    category_id: UUID | None = None
    status: Literal["active", "archived", "all"] = "active"
    sort_by: Literal["name", "sku", "created_at", "updated_at"] = "name"
    sort_direction: Literal["asc", "desc"] = "asc"


class Page[T](BaseModel):
    items: list[T]
    page: int
    page_size: int
    total: int


class ErrorResponse(BaseModel):
    detail: str
