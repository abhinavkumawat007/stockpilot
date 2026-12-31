from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    FetchedValue,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UpdatedAt:
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), server_onupdate=FetchedValue()
    )


class Workspace(CreatedAt, Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        UniqueConstraint("owner_subject", name="uq_workspaces_owner_subject"),
        UniqueConstraint("id", "owner_subject", name="uq_workspaces_id_owner_subject"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    owner_subject: Mapped[UUID]


class Category(CreatedAt, UpdatedAt, Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_categories_workspace_id_id"),
        Index("uq_categories_workspace_name", "workspace_id", text("lower(btrim(name))"), unique=True),
        CheckConstraint("btrim(name) <> ''", name="ck_categories_name_nonblank"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", name="fk_categories_workspace", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)

    workspace: Mapped[Workspace] = relationship()


class Product(CreatedAt, UpdatedAt, Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_products_workspace_id_id"),
        ForeignKeyConstraint(
            ["workspace_id", "category_id"], ["categories.workspace_id", "categories.id"],
            name="fk_products_workspace_category", ondelete="RESTRICT",
        ),
        Index("uq_products_workspace_sku", "workspace_id", text("lower(btrim(sku))"), unique=True),
        Index("ix_products_workspace_category", "workspace_id", "category_id"),
        Index("ix_products_workspace_name", "workspace_id", "name", "id"),
        CheckConstraint("btrim(sku) <> '' AND btrim(name) <> '' AND btrim(base_unit) <> ''", name="ck_products_labels"),
        CheckConstraint(
            "reorder_threshold BETWEEN 0 AND 9007199254740991",
            name="ck_products_reorder_threshold",
        ),
        CheckConstraint(
            "(unit_cost IS NULL AND currency IS NULL) OR "
            "(unit_cost IS NOT NULL AND unit_cost >= 0 AND unit_cost <> 'NaN'::numeric "
            "AND currency IS NOT NULL AND currency ~ '^[A-Z]{3}$')",
            name="ck_products_cost_currency",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    workspace_id: Mapped[UUID]
    category_id: Mapped[UUID]
    sku: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    base_unit: Mapped[str] = mapped_column(String(32))
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    reorder_threshold: Mapped[int | None] = mapped_column(BigInteger)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))

    category: Mapped[Category] = relationship()


    @classmethod
    def in_catalog(cls):
        return ~select(ProductDeletion.product_id).where(
            ProductDeletion.workspace_id == cls.workspace_id, ProductDeletion.product_id == cls.id,
        ).exists()


class ProductDeletion(Base):
    __tablename__ = "product_deletions"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
                             name="fk_deletion_product", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "deleted_by"], ["workspaces.id", "workspaces.owner_subject"],
                             name="fk_deletion_owner", ondelete="RESTRICT"),
    )
    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    product_id: Mapped[UUID] = mapped_column(primary_key=True)
    deleted_by: Mapped[UUID]
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class InventoryBalance(UpdatedAt, Base):
    __tablename__ = "inventory_balances"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
            name="fk_inventory_balances_workspace_product", ondelete="RESTRICT",
        ),
        CheckConstraint("on_hand BETWEEN 0 AND 9007199254740991", name="ck_inventory_balances_on_hand"),
    )

    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    product_id: Mapped[UUID] = mapped_column(primary_key=True)
    on_hand: Mapped[int] = mapped_column(BigInteger)

    product: Mapped[Product] = relationship()


class StockMovement(CreatedAt, Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
            name="fk_stock_movements_workspace_product", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "actor_subject"], ["workspaces.id", "workspaces.owner_subject"],
            name="fk_stock_movements_workspace_actor", ondelete="RESTRICT",
        ),
        CheckConstraint(
            "quantity_delta BETWEEN -9007199254740991 AND 9007199254740991 AND "
            "((movement_type = 'received' AND quantity_delta > 0) OR "
            "(movement_type = 'shipped' AND quantity_delta < 0) OR "
            "(movement_type = 'adjusted' AND quantity_delta <> 0) OR "
            "(movement_type = 'opened' AND quantity_delta >= 0))",
            name="ck_stock_movements_type_quantity",
        ),
        UniqueConstraint("workspace_id", "idempotency_key", name="uq_stock_movements_workspace_key"),
        UniqueConstraint("workspace_id", "product_id", "id", name="uq_stock_movements_product_identity"),
        CheckConstraint(
            "(idempotency_key IS NULL AND request_hash IS NULL AND on_hand_after IS NULL AND movement_type <> 'opened') "
            "OR (idempotency_key IS NOT NULL AND request_hash IS NOT NULL AND actor_subject IS NOT NULL "
            "AND on_hand_after IS NOT NULL AND on_hand_after BETWEEN 0 AND 9007199254740991 "
            "AND (movement_type NOT IN ('opened', 'adjusted') OR (reason IS NOT NULL AND length(btrim(reason)) >= 8)) "
            "AND (movement_type <> 'opened' OR on_hand_after = quantity_delta))",
            name="ck_stock_movements_posting",
        ),
        Index("uq_stock_movements_opening", "workspace_id", "product_id", unique=True,
              postgresql_where=text("movement_type = 'opened'")),
        Index("ix_stock_movements_workspace_time", "workspace_id", text("occurred_at DESC"), text("id DESC")),
        Index(
            "ix_stock_movements_workspace_product_time",
            "workspace_id", "product_id", text("occurred_at DESC"), text("id DESC"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    workspace_id: Mapped[UUID]
    product_id: Mapped[UUID]
    movement_type: Mapped[str] = mapped_column(String(16))
    quantity_delta: Mapped[int] = mapped_column(BigInteger)
    transaction_reference: Mapped[str | None] = mapped_column(String(120))
    reason: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor_subject: Mapped[UUID | None]
    idempotency_key: Mapped[UUID | None]
    request_hash: Mapped[str | None] = mapped_column(String(64))
    on_hand_after: Mapped[int | None] = mapped_column(BigInteger)

    product: Mapped[Product] = relationship()
