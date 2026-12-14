"""Add workspace ownership and the inventory schema."""

from alembic import op
import sqlalchemy as sa

revision = "0002_inventory"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def uuid_id():
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True)


def timestamp(name):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def upgrade() -> None:
    op.create_table(
        "workspaces",
        uuid_id(),
        sa.Column("owner_subject", sa.Uuid(), nullable=False),
        timestamp("created_at"),
        sa.UniqueConstraint("id", "owner_subject", name="uq_workspaces_id_owner_subject"),
        sa.UniqueConstraint("owner_subject", name="uq_workspaces_owner_subject"),
    )
    op.create_table(
        "categories",
        uuid_id(),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text()),
        timestamp("created_at"),
        timestamp("updated_at"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], name="fk_categories_workspace", ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("workspace_id", "id", name="uq_categories_workspace_id_id"),
        sa.CheckConstraint("btrim(name) <> ''", name="ck_categories_name_nonblank"),
    )
    op.create_index(
        "uq_categories_workspace_name", "categories", ["workspace_id", sa.text("lower(btrim(name))")], unique=True
    )
    op.create_table(
        "products",
        uuid_id(),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("sku", sa.String(80), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("base_unit", sa.String(32), nullable=False),
        sa.Column("unit_cost", sa.Numeric(18, 4)),
        sa.Column("currency", sa.String(3)),
        sa.Column("reorder_threshold", sa.BigInteger()),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        timestamp("created_at"),
        timestamp("updated_at"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "category_id"], ["categories.workspace_id", "categories.id"],
            name="fk_products_workspace_category", ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("workspace_id", "id", name="uq_products_workspace_id_id"),
        sa.CheckConstraint(
            "btrim(sku) <> '' AND btrim(name) <> '' AND btrim(base_unit) <> ''", name="ck_products_labels"
        ),
        sa.CheckConstraint(
            "reorder_threshold BETWEEN 0 AND 9007199254740991", name="ck_products_reorder_threshold",
        ),
        sa.CheckConstraint(
            "(unit_cost IS NULL AND currency IS NULL) OR "
            "(unit_cost IS NOT NULL AND unit_cost >= 0 AND unit_cost <> 'NaN'::numeric "
            "AND currency IS NOT NULL AND currency ~ '^[A-Z]{3}$')",
            name="ck_products_cost_currency",
        ),
    )
    op.create_index(
        "uq_products_workspace_sku", "products", ["workspace_id", sa.text("lower(btrim(sku))")], unique=True
    )
    op.create_index("ix_products_workspace_category", "products", ["workspace_id", "category_id"])
    op.create_index("ix_products_workspace_name", "products", ["workspace_id", "name", "id"])

    op.create_table(
        "inventory_balances",
        sa.Column("workspace_id", sa.Uuid(), primary_key=True),
        sa.Column("product_id", sa.Uuid(), primary_key=True),
        sa.Column("on_hand", sa.BigInteger(), nullable=False),
        timestamp("updated_at"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
            name="fk_inventory_balances_workspace_product", ondelete="RESTRICT",
        ),
        sa.CheckConstraint("on_hand BETWEEN 0 AND 9007199254740991", name="ck_inventory_balances_on_hand"),
    )
    op.create_table(
        "stock_movements",
        uuid_id(),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("movement_type", sa.String(16), nullable=False),
        sa.Column("quantity_delta", sa.BigInteger(), nullable=False),
        sa.Column("transaction_reference", sa.String(120)),
        sa.Column("reason", sa.Text()),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_subject", sa.Uuid()),
        timestamp("created_at"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
            name="fk_stock_movements_workspace_product", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "actor_subject"], ["workspaces.id", "workspaces.owner_subject"],
            name="fk_stock_movements_workspace_actor", ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "quantity_delta BETWEEN -9007199254740991 AND 9007199254740991 AND "
            "((movement_type = 'received' AND quantity_delta > 0) OR "
            "(movement_type = 'shipped' AND quantity_delta < 0) OR "
            "(movement_type = 'adjusted' AND quantity_delta <> 0))",
            name="ck_stock_movements_type_quantity",
        ),
    )
    op.create_index(
        "ix_stock_movements_workspace_time", "stock_movements",
        ["workspace_id", sa.text("occurred_at DESC"), sa.text("id DESC")],
    )
    op.create_index(
        "ix_stock_movements_workspace_product_time", "stock_movements",
        ["workspace_id", "product_id", sa.text("occurred_at DESC"), sa.text("id DESC")],
    )

    op.execute("""
        CREATE FUNCTION inventory_set_updated_at() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            NEW.updated_at := statement_timestamp();
            RETURN NEW;
        END;
        $$
    """)
    for table in ("categories", "products", "inventory_balances"):
        op.execute(f"""
            CREATE TRIGGER set_updated_at BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION inventory_set_updated_at()
        """)


def downgrade() -> None:
    # These tables contain business history once inventory writes go live.
    op.drop_table("stock_movements")
    op.drop_table("inventory_balances")
    op.drop_table("products")
    op.drop_table("categories")
    op.drop_table("workspaces")
    op.execute("DROP FUNCTION inventory_set_updated_at()")
