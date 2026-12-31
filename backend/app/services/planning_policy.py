"""Owner approvals reference an exact version of the existing supplier terms."""
from datetime import date, timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Product, ReplenishmentPolicy, SupplierProduct, Workspace
from app.schemas.replenishment import PolicyRead, PolicyResult, PolicyWrite
from app.services.catalog import catalog_write, lock_product
from app.services.suppliers import active_supplier


def calendar_delivery_date(placement: date, days: int) -> date:
    if type(days) is not int or not 0 <= days <= 3650:
        raise ValueError("Invalid calendar lead time.")
    return placement + timedelta(days=days)


def begin_snapshot(db: Session) -> None:
    # First statement on a fresh request session. Settings end with the transaction.
    db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))


def owned_product(db: Session, subject: UUID, product_id: UUID) -> Product:
    product = db.scalar(select(Product).join(Workspace, Product.workspace_id == Workspace.id)
                        .where(Workspace.owner_subject == subject, Product.id == product_id, Product.in_catalog()))
    if product is None:
        raise HTTPException(404, "Product not found.")
    return product


def latest(db: Session, workspace: UUID, product_id: UUID) -> ReplenishmentPolicy | None:
    policy = ReplenishmentPolicy
    return db.scalar(select(policy).where(policy.workspace_id == workspace, policy.product_id == product_id)
                     .order_by(policy.revision.desc()).limit(1))


def read_policy(db: Session, subject: UUID, product_id: UUID) -> PolicyResult:
    begin_snapshot(db)
    product = owned_product(db, subject, product_id)
    row = latest(db, product.workspace_id, product_id)
    return PolicyResult(product_id=product_id, policy=PolicyRead.model_validate(row) if row else None)


def approve_policy(db: Session, subject: UUID, product_id: UUID, data: PolicyWrite) -> PolicyResult:
    if not data.approved:
        raise HTTPException(422, "Explicit approval is required.")
    with catalog_write(db):
        workspace = db.scalar(select(Workspace.id).join(Product, Product.workspace_id == Workspace.id)
                              .where(Workspace.owner_subject == subject, Product.id == product_id, Product.in_catalog()))
        if workspace is None:
            raise HTTPException(404, "Product not found.")
        # Same lock order as supplier terms maintenance. Product serializes different suppliers too.
        active_supplier(db, workspace, data.supplier_id)
        product = lock_product(db, workspace, product_id)
        if not product.is_active or product.base_unit != data.base_unit:
            raise HTTPException(409, "Check product status and base unit.")
        terms = db.get(SupplierProduct, (workspace, data.supplier_id, product_id))
        if terms is None:
            raise HTTPException(409, "Link this supplier to the product first.")
        if terms.lead_time_days is None:
            raise HTTPException(409, "Configure the supplier lead time first.")
        if terms.updated_at != data.terms_updated_at:
            raise HTTPException(409, "Supplier terms changed. Review them again.")
        prior = latest(db, workspace, product_id)
        if data.expected_revision != (prior.revision if prior else 0):
            raise HTTPException(409, "Policy changed. Reload before approving.")
        row = ReplenishmentPolicy(
            workspace_id=workspace, product_id=product_id, approved_by=subject,
            revision=data.expected_revision + 1, lead_time_days=terms.lead_time_days,
            minimum_order_quantity=terms.minimum_order_quantity,
            **data.model_dump(exclude={"expected_revision", "approved"}),
        )
        db.add(row)
        db.flush()
        return PolicyResult(product_id=product_id, policy=PolicyRead.model_validate(row))
