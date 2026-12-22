"""Each row records one explicit, immutable owner approval."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKeyConstraint, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ReplenishmentPolicy(Base):
    __tablename__ = "replenishment_policies"
    __table_args__ = (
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

    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    product_id: Mapped[UUID] = mapped_column(primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[UUID]
    base_unit: Mapped[str] = mapped_column(String(32))
    terms_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lead_time_days: Mapped[int]
    minimum_order_quantity: Mapped[int] = mapped_column(BigInteger)
    lead_time_basis: Mapped[str] = mapped_column(String(20))
    review_days: Mapped[int]
    safety_stock_units: Mapped[int] = mapped_column(BigInteger)
    order_multiple: Mapped[int] = mapped_column(BigInteger)
    reservation_mode: Mapped[str] = mapped_column(String(40))
    approved_by: Mapped[UUID]
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
