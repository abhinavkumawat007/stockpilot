from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.schemas.catalog import Currency, ListParams, Money, UnitCost, UtcTimestamp, non_null, trim_spaces
from app.schemas.movements import MAX_QUANTITY

Label = Annotated[str, Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_spaces)]
Reference = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_spaces)]
Notes = Annotated[str, Field(max_length=4000, pattern=r"^[^\x00]*$")]
Email = Annotated[str, Field(max_length=254, pattern=r"^[^\s\x00@]+@[^\s\x00@]+\.[^\s\x00@]+$"), BeforeValidator(trim_spaces)]
Phone = Annotated[str, Field(min_length=1, max_length=48, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_spaces)]
Quantity = Annotated[int, Field(strict=True, ge=1, le=MAX_QUANTITY)]
OrderStatus = Literal["draft", "ordered", "partially_received", "received", "cancelled"]


class StrictFields(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SupplierContacts(StrictFields):
    contact_name: Label | None = None
    email: Email | None = None
    phone: Phone | None = None
    address: Notes | None = None
    notes: Notes | None = None


class SupplierCreate(SupplierContacts):
    name: Label


class SupplierPatch(SupplierContacts):
    name: Annotated[Label | SkipJsonSchema[None], BeforeValidator(non_null)] = None

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set:
            raise ValueError("Provide fields to change")
        return self


class SupplierRead(SupplierContacts):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    is_active: bool
    created_at: UtcTimestamp
    updated_at: UtcTimestamp


class SupplierList(ListParams):
    status: Literal["all", "active", "archived"] = "all"
    sort_by: Literal["name", "created_at"] = "name"
    sort_direction: Literal["asc", "desc"] = "asc"


class AssociationInput(StrictFields):
    supplier_reference: Reference | None = None
    lead_time_days: Annotated[int, Field(strict=True, ge=0, le=3650)] | None = None
    minimum_order_quantity: Quantity = 1
    unit_cost: UnitCost | None = None
    currency: Currency | None = None

    @model_validator(mode="after")
    def cost_pair(self):
        if (self.unit_cost is None) != (self.currency is None):
            raise ValueError("Enter cost and currency together")
        return self


class AssociationRead(BaseModel):
    product_id: UUID
    product_name: str
    sku: str
    base_unit: str
    supplier_reference: str | None
    lead_time_days: int | None
    minimum_order_quantity: int
    unit_cost: Money | None
    currency: str | None


class OrderItemInput(StrictFields):
    product_id: UUID
    ordered_quantity: Quantity
    unit_cost: UnitCost


class OrderDraft(StrictFields):
    supplier_id: UUID
    reference: Reference
    currency: Currency
    order_date: date
    expected_delivery_date: date | None = None
    notes: Notes | None = None
    items: Annotated[list[OrderItemInput], Field(min_length=1, max_length=50)]

    @model_validator(mode="after")
    def valid_draft(self):
        if len({item.product_id for item in self.items}) != len(self.items):
            raise ValueError("Use one order line per product")
        if self.expected_delivery_date is not None and self.expected_delivery_date < self.order_date:
            raise ValueError("Delivery date must be on or after the order date")
        return self


class OrderList(ListParams):
    status: OrderStatus | None = None
    supplier_id: UUID | None = None


class OrderSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    supplier_id: UUID
    supplier_name: str
    reference: str
    status: OrderStatus
    currency: str
    order_date: date
    expected_delivery_date: date | None
    total_cost: Money
    created_at: UtcTimestamp
    updated_at: UtcTimestamp


class OrderItemRead(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str
    sku: str
    base_unit: str
    ordered_quantity: int
    received_quantity: int
    cancelled_quantity: int
    outstanding_quantity: int
    unit_cost: Money
    line_total: Money


class OrderRead(OrderSummary):
    notes: str | None
    actor_subject: UUID
    submitted_at: UtcTimestamp | None
    submitted_by: UUID | None
    cancelled_at: UtcTimestamp | None
    cancelled_by: UUID | None
    items: list[OrderItemRead]


class ReceiptItemInput(StrictFields):
    order_item_id: UUID
    quantity: Quantity


class ReceiptCreate(StrictFields):
    idempotency_key: UUID
    reference: Reference | None = None
    notes: Notes | None = None
    items: Annotated[list[ReceiptItemInput], Field(min_length=1, max_length=50)]

    @model_validator(mode="after")
    def unique_lines(self):
        if len({item.order_item_id for item in self.items}) != len(self.items):
            raise ValueError("Use one receipt line per order item")
        return self


class ReceiptItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    order_item_id: UUID
    product_id: UUID
    movement_id: UUID
    quantity: int


class ReceiptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    order_id: UUID
    reference: str | None
    notes: str | None
    created_at: UtcTimestamp
    actor_subject: UUID
    order_status_after: Literal["partially_received", "received"]
    items: list[ReceiptItemRead]
