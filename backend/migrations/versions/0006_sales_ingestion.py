"""Preserve owner attestation and immutable accepted CSV provenance."""

from alembic import op
import sqlalchemy as sa

revision = "0006_sales_ingestion"
down_revision = "0005_daily_sales"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sales_imports",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("actor_subject", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("filename", sa.String(128), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("csv_text", sa.Text(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("created_count", sa.Integer(), nullable=False),
        sa.Column("identical_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.clock_timestamp(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["workspace_id", "actor_subject"], ["workspaces.id", "workspaces.owner_subject"],
                                name="fk_sales_import_actor", ondelete="RESTRICT"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_sales_import_workspace_id"),
        sa.UniqueConstraint("workspace_id", "idempotency_key", name="uq_sales_import_workspace_key"),
        sa.CheckConstraint("btrim(filename) <> ''", name="ck_sales_import_filename"),
        sa.CheckConstraint("octet_length(csv_text) BETWEEN 1 AND 262144", name="ck_sales_import_size"),
        sa.CheckConstraint("row_count BETWEEN 1 AND 500 AND created_count >= 0 AND identical_count >= 0 "
                           "AND created_count + identical_count = row_count", name="ck_sales_import_counts"),
        sa.CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$' AND request_hash ~ '^[0-9a-f]{64}$'",
                           name="ck_sales_import_hashes"),
    )
    with op.batch_alter_table("daily_sales_observations") as batch:
        batch.add_column(sa.Column("ingestion_method", sa.String(12), nullable=True))
        batch.add_column(sa.Column("recorded_by_subject", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("reported_source_reference", sa.String(256), nullable=True))
        batch.add_column(sa.Column("attestation_method", sa.String(24), nullable=True))
        batch.add_column(sa.Column("import_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("import_row", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_daily_sales_recorder", "workspaces", ["workspace_id", "recorded_by_subject"],
                                 ["id", "owner_subject"], ondelete="RESTRICT")
        batch.create_foreign_key("fk_daily_sales_import", "sales_imports", ["workspace_id", "import_id"],
                                 ["workspace_id", "id"], ondelete="RESTRICT")
        batch.create_unique_constraint("uq_daily_sales_import_row", ["workspace_id", "import_id", "import_row"])
        batch.create_check_constraint("ck_daily_sales_ingestion",
            "(ingestion_method IS NULL AND recorded_by_subject IS NULL AND reported_source_reference IS NULL "
            "AND attestation_method IS NULL AND import_id IS NULL AND import_row IS NULL) OR "
            "(ingestion_method IS NOT NULL AND recorded_by_subject IS NOT NULL AND source_reference IS NOT NULL "
            "AND ((ingestion_method = 'manual' AND import_id IS NULL AND import_row IS NULL) OR "
            "(ingestion_method = 'csv' AND import_id IS NOT NULL AND import_row IS NOT NULL AND import_row BETWEEN 2 AND 501)) "
            "AND ((attestation_method IS NULL AND verified_at IS NULL AND verified_by_subject IS NULL) OR "
            "(attestation_method IS NOT NULL AND attestation_method = 'user_attested' AND verified_at IS NOT NULL "
            "AND verified_by_subject IS NOT NULL AND verified_by_subject = recorded_by_subject "
            "AND coverage_status = 'complete')))")
    op.execute("""
        CREATE FUNCTION sales_import_reject_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Accepted sales imports are immutable.'
                USING ERRCODE = '23514', CONSTRAINT = 'ck_sales_import_immutable';
        END; $$
    """)
    op.execute("CREATE TRIGGER sales_import_immutable BEFORE UPDATE OR DELETE ON sales_imports "
               "FOR EACH ROW EXECUTE FUNCTION sales_import_reject_mutation()")


def downgrade() -> None:
    op.execute("LOCK TABLE daily_sales_observations, sales_imports IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text(
        "SELECT EXISTS (SELECT 1 FROM sales_imports) OR "
        "EXISTS (SELECT 1 FROM daily_sales_observations WHERE ingestion_method IS NOT NULL)"
    )):
        raise RuntimeError("Sales ingestion history exists. Preserve it and use a forward migration.")
    with op.batch_alter_table("daily_sales_observations") as batch:
        batch.drop_constraint("ck_daily_sales_ingestion", type_="check")
        batch.drop_constraint("uq_daily_sales_import_row", type_="unique")
        batch.drop_constraint("fk_daily_sales_import", type_="foreignkey")
        batch.drop_constraint("fk_daily_sales_recorder", type_="foreignkey")
        for column in ("import_row", "import_id", "attestation_method", "reported_source_reference",
                       "recorded_by_subject", "ingestion_method"):
            batch.drop_column(column)
    op.drop_table("sales_imports")
    op.execute("DROP FUNCTION sales_import_reject_mutation()")
