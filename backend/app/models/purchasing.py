from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint,
    Index, Integer, Numeric, String, Text, UniqueConstraint, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.inventory import CreatedAt, UpdatedAt

max_units = 9_007_199_254_740_991


class Supplier(CreatedAt, UpdatedAt, Base):
    __tablename__ = "suppliers"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_suppliers_workspace_id"),
        Index("uq_suppliers_workspace_name", "workspace_id", text("lower(btrim(name))"), unique=True),
        CheckConstraint("btrim(name) <> ''", name="ck_suppliers_name"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", name="fk_suppliers_workspace", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(160))
    contact_name: Mapped[str | None] = mapped_column(String(160))
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(48))
    address: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class SupplierProduct(CreatedAt, UpdatedAt, Base):
    __tablename__ = "supplier_products"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "supplier_id"], ["suppliers.workspace_id", "suppliers.id"],
                             name="fk_supplier_products_supplier", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
                             name="fk_supplier_products_product", ondelete="RESTRICT"),
        Index("ix_supplier_products_product", "workspace_id", "product_id"),
        CheckConstraint("lead_time_days BETWEEN 0 AND 3650", name="ck_supplier_products_lead_time"),
        CheckConstraint(f"minimum_order_quantity BETWEEN 1 AND {max_units}", name="ck_supplier_products_moq"),
        CheckConstraint(
            "(unit_cost IS NULL AND currency IS NULL) OR (unit_cost IS NOT NULL AND unit_cost >= 0 "
            "AND unit_cost <> 'NaN'::numeric AND currency IS NOT NULL AND currency ~ '^[A-Z]{3}$')",
            name="ck_supplier_products_cost_currency",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    supplier_id: Mapped[UUID] = mapped_column(primary_key=True)
    product_id: Mapped[UUID] = mapped_column(primary_key=True)
    supplier_reference: Mapped[str | None] = mapped_column(String(120))
    lead_time_days: Mapped[int | None] = mapped_column(Integer)
    minimum_order_quantity: Mapped[int] = mapped_column(BigInteger, server_default=text("1"))
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    currency: Mapped[str | None] = mapped_column(String(3))


class PurchaseOrder(CreatedAt, UpdatedAt, Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_purchase_orders_workspace_id"),
        Index("uq_purchase_orders_reference", "workspace_id", text("lower(btrim(reference))"), unique=True),
        Index("ix_purchase_orders_status", "workspace_id", "status", "created_at", "id"),
        Index("ix_purchase_orders_supplier", "workspace_id", "supplier_id"),
        ForeignKeyConstraint(["workspace_id", "supplier_id"], ["suppliers.workspace_id", "suppliers.id"],
                             name="fk_purchase_orders_supplier", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "actor_subject"], ["workspaces.id", "workspaces.owner_subject"],
                             name="fk_purchase_orders_actor", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "submitted_by"], ["workspaces.id", "workspaces.owner_subject"],
                             name="fk_purchase_orders_submit_actor", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "cancelled_by"], ["workspaces.id", "workspaces.owner_subject"],
                             name="fk_purchase_orders_cancel_actor", ondelete="RESTRICT"),
        CheckConstraint("btrim(reference) <> ''", name="ck_purchase_orders_reference"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_purchase_orders_currency"),
        CheckConstraint("expected_delivery_date >= order_date", name="ck_purchase_orders_dates"),
        CheckConstraint(
            "status IN ('draft','ordered','partially_received','received','cancelled') AND "
            "(submitted_at IS NULL) = (submitted_by IS NULL) AND "
            "(status NOT IN ('ordered','partially_received','received') OR submitted_at IS NOT NULL) AND "
            "(status = 'cancelled') = (cancelled_at IS NOT NULL) AND "
            "(cancelled_at IS NULL) = (cancelled_by IS NULL)",
            name="ck_purchase_orders_lifecycle",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    workspace_id: Mapped[UUID]
    supplier_id: Mapped[UUID]
    actor_subject: Mapped[UUID]
    reference: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'draft'"))
    currency: Mapped[str] = mapped_column(String(3))
    order_date: Mapped[date] = mapped_column(Date)
    expected_delivery_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_by: Mapped[UUID | None]
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by: Mapped[UUID | None]


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"
    __table_args__ = (
        UniqueConstraint("workspace_id", "order_id", "product_id", name="uq_purchase_order_items_product"),
        UniqueConstraint("workspace_id", "order_id", "product_id", "id", name="uq_purchase_order_items_identity"),
        Index("ix_purchase_order_items_product", "workspace_id", "product_id"),
        ForeignKeyConstraint(["workspace_id", "order_id"], ["purchase_orders.workspace_id", "purchase_orders.id"],
                             name="fk_purchase_order_items_order", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
                             name="fk_purchase_order_items_product", ondelete="RESTRICT"),
        CheckConstraint(
            f"ordered_quantity BETWEEN 1 AND {max_units} AND received_quantity BETWEEN 0 AND ordered_quantity "
            "AND cancelled_quantity BETWEEN 0 AND ordered_quantity - received_quantity",
            name="ck_purchase_order_items_quantities",
        ),
        CheckConstraint("unit_cost >= 0 AND unit_cost <> 'NaN'::numeric", name="ck_purchase_order_items_cost"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    workspace_id: Mapped[UUID]
    order_id: Mapped[UUID]
    product_id: Mapped[UUID]
    base_unit: Mapped[str] = mapped_column(String(32))
    ordered_quantity: Mapped[int] = mapped_column(BigInteger)
    received_quantity: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    cancelled_quantity: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4))


class PurchaseReceipt(CreatedAt, Base):
    __tablename__ = "purchase_receipts"
    __table_args__ = (
        UniqueConstraint("workspace_id", "idempotency_key", name="uq_purchase_receipts_key"),
        UniqueConstraint("workspace_id", "order_id", "id", name="uq_purchase_receipts_identity"),
        Index("ix_purchase_receipts_order_time", "workspace_id", "order_id", text("created_at DESC"), text("id DESC")),
        ForeignKeyConstraint(["workspace_id", "order_id"], ["purchase_orders.workspace_id", "purchase_orders.id"],
                             name="fk_purchase_receipts_order", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "actor_subject"], ["workspaces.id", "workspaces.owner_subject"],
                             name="fk_purchase_receipts_actor", ondelete="RESTRICT"),
        CheckConstraint("order_status_after IN ('partially_received','received')", name="ck_purchase_receipts_status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    workspace_id: Mapped[UUID]
    order_id: Mapped[UUID]
    actor_subject: Mapped[UUID]
    idempotency_key: Mapped[UUID]
    request_hash: Mapped[str] = mapped_column(String(64))
    order_status_after: Mapped[str] = mapped_column(String(20))
    reference: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)


class PurchaseReceiptItem(Base):
    __tablename__ = "purchase_receipt_items"
    __table_args__ = (
        UniqueConstraint("movement_id", name="uq_purchase_receipt_items_movement"),
        ForeignKeyConstraint(
            ["workspace_id", "order_id", "receipt_id"], ["purchase_receipts.workspace_id", "purchase_receipts.order_id",
                                                       "purchase_receipts.id"],
            name="fk_purchase_receipt_items_receipt", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "order_id", "product_id", "order_item_id"],
            ["purchase_order_items.workspace_id", "purchase_order_items.order_id",
             "purchase_order_items.product_id", "purchase_order_items.id"],
            name="fk_purchase_receipt_items_order_item", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "product_id", "movement_id"],
            ["stock_movements.workspace_id", "stock_movements.product_id", "stock_movements.id"],
            name="fk_purchase_receipt_items_movement", ondelete="RESTRICT",
        ),
        CheckConstraint(f"quantity BETWEEN 1 AND {max_units}", name="ck_purchase_receipt_items_quantity"),
    )

    receipt_id: Mapped[UUID] = mapped_column(primary_key=True)
    order_item_id: Mapped[UUID] = mapped_column(primary_key=True)
    workspace_id: Mapped[UUID]
    order_id: Mapped[UUID]
    product_id: Mapped[UUID]
    quantity: Mapped[int] = mapped_column(BigInteger)
    movement_id: Mapped[UUID]
