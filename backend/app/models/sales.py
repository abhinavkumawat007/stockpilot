"""Workspace-owned, revisioned daily customer-sales observations."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKeyConstraint, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DailySalesObservation(Base):
    __tablename__ = "daily_sales_observations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"],
            name="fk_daily_sales_product", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "verified_by_subject"], ["workspaces.id", "workspaces.owner_subject"],
            name="fk_daily_sales_verifier", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "product_id", "business_date", "previous_revision"],
            ["daily_sales_observations.workspace_id", "daily_sales_observations.product_id",
             "daily_sales_observations.business_date", "daily_sales_observations.revision"],
            name="fk_daily_sales_previous_revision", ondelete="RESTRICT",
        ),
        UniqueConstraint("workspace_id", "idempotency_key", name="uq_daily_sales_workspace_key"),
        CheckConstraint(
            "(revision = 1 AND previous_revision IS NULL AND correction_reason IS NULL) OR "
            "(revision > 1 AND previous_revision IS NOT NULL AND previous_revision = revision - 1 "
            "AND correction_reason IS NOT NULL AND btrim(correction_reason) <> '')",
            name="ck_daily_sales_revision",
        ),
        CheckConstraint("units_sold BETWEEN 0 AND 9007199254740991", name="ck_daily_sales_quantity"),
        CheckConstraint(
            "(coverage_status = 'complete' AND units_sold IS NOT NULL) OR "
            "coverage_status = 'partial' OR (coverage_status = 'unknown' AND units_sold IS NULL)",
            name="ck_daily_sales_coverage",
        ),
        CheckConstraint("business_timezone = 'UTC'", name="ck_daily_sales_timezone"),
        CheckConstraint("btrim(base_unit) <> ''", name="ck_daily_sales_unit"),
        CheckConstraint(
            "source_kind IN ('customer_sales_report', 'customer_sales_events', 'unknown') "
            "AND (source_reference IS NULL OR btrim(source_reference) <> '')",
            name="ck_daily_sales_source",
        ),
        CheckConstraint(
            "(verified_at IS NULL AND verified_by_subject IS NULL) OR "
            "(verified_at IS NOT NULL AND verified_by_subject IS NOT NULL "
            "AND source_kind IN ('customer_sales_report', 'customer_sales_events') "
            "AND source_reference IS NOT NULL "
            "AND verified_at >= ((business_date + 1)::timestamp AT TIME ZONE 'UTC') "
            "AND verified_at <= created_at)",
            name="ck_daily_sales_verification",
        ),
        CheckConstraint(
            "business_date BETWEEN DATE '0001-01-01' AND DATE '9999-12-31' "
            "AND business_date <= (created_at AT TIME ZONE 'UTC')::date",
            name="ck_daily_sales_date",
        ),
        CheckConstraint("request_hash ~ '^[0-9a-f]{64}$'", name="ck_daily_sales_request_hash"),
        ForeignKeyConstraint(
            ["workspace_id", "recorded_by_subject"], ["workspaces.id", "workspaces.owner_subject"],
            name="fk_daily_sales_recorder", ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "import_id"], ["sales_imports.workspace_id", "sales_imports.id"],
            name="fk_daily_sales_import", ondelete="RESTRICT",
        ),
        UniqueConstraint("workspace_id", "import_id", "import_row", name="uq_daily_sales_import_row"),
        CheckConstraint(
            "(ingestion_method IS NULL AND recorded_by_subject IS NULL AND reported_source_reference IS NULL "
            "AND attestation_method IS NULL AND import_id IS NULL AND import_row IS NULL) OR "
            "(ingestion_method IS NOT NULL AND recorded_by_subject IS NOT NULL AND source_reference IS NOT NULL "
            "AND ((ingestion_method = 'manual' AND import_id IS NULL AND import_row IS NULL) OR "
            "(ingestion_method = 'csv' AND import_id IS NOT NULL AND import_row IS NOT NULL AND import_row BETWEEN 2 AND 501)) "
            "AND ((attestation_method IS NULL AND verified_at IS NULL AND verified_by_subject IS NULL) OR "
            "(attestation_method IS NOT NULL AND attestation_method = 'user_attested' AND verified_at IS NOT NULL "
            "AND verified_by_subject IS NOT NULL AND verified_by_subject = recorded_by_subject "
            "AND coverage_status = 'complete')))",
            name="ck_daily_sales_ingestion",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    product_id: Mapped[UUID] = mapped_column(primary_key=True)
    business_date: Mapped[date] = mapped_column(Date, primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    previous_revision: Mapped[int | None] = mapped_column(Integer)
    business_timezone: Mapped[str] = mapped_column(String(64), server_default="UTC")
    base_unit: Mapped[str] = mapped_column(String(32))
    units_sold: Mapped[int | None] = mapped_column(BigInteger)
    coverage_status: Mapped[str] = mapped_column(String(16))
    source_kind: Mapped[str] = mapped_column(String(32))
    source_reference: Mapped[str | None] = mapped_column(String(256))
    verified_by_subject: Mapped[UUID | None]
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[UUID]
    request_hash: Mapped[str] = mapped_column(String(64))
    correction_reason: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
    ingestion_method: Mapped[str | None] = mapped_column(String(12))
    recorded_by_subject: Mapped[UUID | None]
    reported_source_reference: Mapped[str | None] = mapped_column(String(256))
    attestation_method: Mapped[str | None] = mapped_column(String(24))
    import_id: Mapped[UUID | None]
    import_row: Mapped[int | None] = mapped_column(Integer)
