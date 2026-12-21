"""Add a separate, append-only daily customer-sales observation history."""

from alembic import op
import sqlalchemy as sa

revision = "0005_daily_sales"
down_revision = "0004_purchasing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_sales_observations",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("previous_revision", sa.Integer(), nullable=True),
        sa.Column("business_timezone", sa.String(64), server_default="UTC", nullable=False),
        sa.Column("base_unit", sa.String(32), nullable=False),
        sa.Column("units_sold", sa.BigInteger(), nullable=True),
        sa.Column("coverage_status", sa.String(16), nullable=False),
        sa.Column("source_kind", sa.String(32), nullable=False),
        sa.Column("source_reference", sa.String(256), nullable=True),
        sa.Column("verified_by_subject", sa.Uuid(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("correction_reason", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.clock_timestamp(), nullable=False),
        sa.PrimaryKeyConstraint("workspace_id", "product_id", "business_date", "revision"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
            name="fk_daily_sales_product", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "verified_by_subject"], ["workspaces.id", "workspaces.owner_subject"],
            name="fk_daily_sales_verifier", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "product_id", "business_date", "previous_revision"],
            ["daily_sales_observations.workspace_id", "daily_sales_observations.product_id",
             "daily_sales_observations.business_date", "daily_sales_observations.revision"],
            name="fk_daily_sales_previous_revision", ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("workspace_id", "idempotency_key", name="uq_daily_sales_workspace_key"),
        sa.CheckConstraint(
            "(revision = 1 AND previous_revision IS NULL AND correction_reason IS NULL) OR "
            "(revision > 1 AND previous_revision IS NOT NULL AND previous_revision = revision - 1 "
            "AND correction_reason IS NOT NULL AND btrim(correction_reason) <> '')",
            name="ck_daily_sales_revision",
        ),
        sa.CheckConstraint("units_sold BETWEEN 0 AND 9007199254740991", name="ck_daily_sales_quantity"),
        sa.CheckConstraint(
            "(coverage_status = 'complete' AND units_sold IS NOT NULL) OR "
            "coverage_status = 'partial' OR (coverage_status = 'unknown' AND units_sold IS NULL)",
            name="ck_daily_sales_coverage",
        ),
        sa.CheckConstraint("business_timezone = 'UTC'", name="ck_daily_sales_timezone"),
        sa.CheckConstraint("btrim(base_unit) <> ''", name="ck_daily_sales_unit"),
        sa.CheckConstraint(
            "source_kind IN ('customer_sales_report', 'customer_sales_events', 'unknown') "
            "AND (source_reference IS NULL OR btrim(source_reference) <> '')",
            name="ck_daily_sales_source",
        ),
        sa.CheckConstraint(
            "(verified_at IS NULL AND verified_by_subject IS NULL) OR "
            "(verified_at IS NOT NULL AND verified_by_subject IS NOT NULL "
            "AND source_kind IN ('customer_sales_report', 'customer_sales_events') "
            "AND source_reference IS NOT NULL "
            "AND verified_at >= ((business_date + 1)::timestamp AT TIME ZONE 'UTC') "
            "AND verified_at <= created_at)",
            name="ck_daily_sales_verification",
        ),
        sa.CheckConstraint(
            "business_date BETWEEN DATE '0001-01-01' AND DATE '9999-12-31' "
            "AND business_date <= (created_at AT TIME ZONE 'UTC')::date",
            name="ck_daily_sales_date",
        ),
        sa.CheckConstraint("request_hash ~ '^[0-9a-f]{64}$'", name="ck_daily_sales_request_hash"),
    )
    op.execute("""
        CREATE FUNCTION daily_sales_reject_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Daily sales observations require a new revision.'
                USING ERRCODE = '23514', CONSTRAINT = 'ck_daily_sales_immutable';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER daily_sales_immutable BEFORE UPDATE OR DELETE ON daily_sales_observations
        FOR EACH ROW EXECUTE FUNCTION daily_sales_reject_mutation()
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE daily_sales_observations IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM daily_sales_observations)")):
        raise RuntimeError("Daily sales history exists. Preserve it and use a forward migration.")
    op.drop_table("daily_sales_observations")
    op.execute("DROP FUNCTION daily_sales_reject_mutation()")
