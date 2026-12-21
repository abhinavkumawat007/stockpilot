"""Immutable provenance for accepted customer daily-sales CSV imports."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SalesImport(Base):
    __tablename__ = "sales_imports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "actor_subject"], ["workspaces.id", "workspaces.owner_subject"],
            name="fk_sales_import_actor", ondelete="RESTRICT",
        ),
        UniqueConstraint("workspace_id", "id", name="uq_sales_import_workspace_id"),
        UniqueConstraint("workspace_id", "idempotency_key", name="uq_sales_import_workspace_key"),
        CheckConstraint("btrim(filename) <> ''", name="ck_sales_import_filename"),
        CheckConstraint("octet_length(csv_text) BETWEEN 1 AND 262144", name="ck_sales_import_size"),
        CheckConstraint(
            "row_count BETWEEN 1 AND 500 AND created_count >= 0 AND identical_count >= 0 "
            "AND created_count + identical_count = row_count", name="ck_sales_import_counts",
        ),
        CheckConstraint(
            "content_sha256 ~ '^[0-9a-f]{64}$' AND request_hash ~ '^[0-9a-f]{64}$'",
            name="ck_sales_import_hashes",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    workspace_id: Mapped[UUID]
    actor_subject: Mapped[UUID]
    idempotency_key: Mapped[UUID]
    request_hash: Mapped[str] = mapped_column(String(64))
    filename: Mapped[str] = mapped_column(String(128))
    content_sha256: Mapped[str] = mapped_column(String(64))
    csv_text: Mapped[str] = mapped_column(Text)
    row_count: Mapped[int] = mapped_column(Integer)
    created_count: Mapped[int] = mapped_column(Integer)
    identical_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
