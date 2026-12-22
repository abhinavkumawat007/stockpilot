"""Preserve explicit replenishment policy approvals without backfilling defaults."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import CheckConstraint, ForeignKeyConstraint

revision = "0007_replenishment_policy"
down_revision = "0006_sales_ingestion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "replenishment_policies",
        sa.Column("workspace_id", sa.Uuid(), primary_key=True),
        sa.Column("product_id", sa.Uuid(), primary_key=True),
        sa.Column("revision", sa.Integer(), primary_key=True),
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("base_unit", sa.String(32), nullable=False),
        sa.Column("terms_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lead_time_days", sa.Integer(), nullable=False),
        sa.Column("minimum_order_quantity", sa.BigInteger(), nullable=False),
        sa.Column("lead_time_basis", sa.String(20), nullable=False),
        sa.Column("review_days", sa.Integer(), nullable=False),
        sa.Column("safety_stock_units", sa.BigInteger(), nullable=False),
        sa.Column("order_multiple", sa.BigInteger(), nullable=False),
        sa.Column("reservation_mode", sa.String(40), nullable=False),
        sa.Column("approved_by", sa.Uuid(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.clock_timestamp()),
        ForeignKeyConstraint(["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
                             name="fk_policy_product", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "supplier_id"], ["suppliers.workspace_id", "suppliers.id"],
                             name="fk_policy_supplier", ondelete="RESTRICT"),
        ForeignKeyConstraint(["workspace_id", "approved_by"], ["workspaces.id", "workspaces.owner_subject"],
                             name="fk_policy_owner", ondelete="RESTRICT"),
        CheckConstraint("revision > 0 AND btrim(base_unit) <> ''", name="ck_policy_identity"),
        CheckConstraint("review_days BETWEEN 1 AND 3650 AND lead_time_days BETWEEN 0 AND 3650",
                        name="ck_policy_days"),
        CheckConstraint("safety_stock_units BETWEEN 0 AND 9007199254740991 AND "
                        "order_multiple BETWEEN 1 AND 9007199254740991 AND "
                        "minimum_order_quantity BETWEEN 1 AND 9007199254740991", name="ck_policy_quantities"),
        CheckConstraint("lead_time_basis IN ('calendar_days','business_days') AND "
                        "reservation_mode IN ('strict','owner_attests_no_reservations')", name="ck_policy_modes"),
    )
    op.execute("""
        CREATE FUNCTION policy_reject_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Policy approvals are immutable.' USING ERRCODE = '23514';
        END; $$
    """)
    op.execute("CREATE TRIGGER policy_immutable BEFORE UPDATE OR DELETE ON replenishment_policies "
               "FOR EACH ROW EXECUTE FUNCTION policy_reject_mutation()")


def downgrade() -> None:
    op.execute("LOCK TABLE replenishment_policies IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM replenishment_policies)")):
        raise RuntimeError("Policy history exists. Preserve it and use a forward migration.")
    op.drop_table("replenishment_policies")
    op.execute("DROP FUNCTION policy_reject_mutation()")
