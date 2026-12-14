from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import Product, Supplier, SupplierProduct
from app.schemas.catalog import ListParams, Page
from app.schemas.purchasing import AssociationInput, AssociationRead, SupplierCreate, SupplierList, SupplierPatch, SupplierRead
from app.services.catalog import catalog_write, lock_product


def supplier_for(db: Session, workspace: UUID, identifier: UUID, *, lock: bool = False) -> Supplier:
    query = select(Supplier).where(Supplier.workspace_id == workspace, Supplier.id == identifier)
    supplier = db.scalar(query.with_for_update() if lock else query)
    if supplier is None:
        raise HTTPException(404, "Supplier not found.")
    return supplier


def active_supplier(db: Session, workspace: UUID, identifier: UUID) -> Supplier:
    supplier = supplier_for(db, workspace, identifier, lock=True)
    if not supplier.is_active:
        raise HTTPException(409, "Archived suppliers cannot be used for new orders or terms.")
    return supplier


def list_suppliers(db: Session, workspace: UUID, params: SupplierList) -> Page[SupplierRead]:
    query = select(Supplier).where(Supplier.workspace_id == workspace)
    if params.status != "all":
        query = query.where(Supplier.is_active.is_(params.status == "active"))
    if params.q:
        query = query.where(or_(Supplier.name.icontains(params.q, autoescape=True),
                                Supplier.contact_name.icontains(params.q, autoescape=True),
                                Supplier.email.icontains(params.q, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    sort = func.lower(Supplier.name) if params.sort_by == "name" else Supplier.created_at
    rows = db.scalars(query.order_by(sort.asc() if params.sort_direction == "asc" else sort.desc(), Supplier.id)
                      .offset(params.offset).limit(params.page_size))
    return Page[SupplierRead](items=[SupplierRead.model_validate(row) for row in rows],
                              page=params.page, page_size=params.page_size, total=total or 0)


def save_supplier(
    db: Session, workspace: UUID, data: SupplierCreate | SupplierPatch, identifier: UUID | None = None,
) -> SupplierRead:
    with catalog_write(db):
        if identifier is None:
            supplier = Supplier(workspace_id=workspace, **data.model_dump())
            db.add(supplier)
        else:
            supplier = supplier_for(db, workspace, identifier, lock=True)
            for field, value in data.model_dump(exclude_unset=True).items():
                setattr(supplier, field, value)
        db.flush()
        return SupplierRead.model_validate(supplier)


def set_active(db: Session, workspace: UUID, identifier: UUID, enabled: bool) -> SupplierRead:
    with catalog_write(db):
        supplier = supplier_for(db, workspace, identifier, lock=True)
        supplier.is_active = enabled
        db.flush()
        return SupplierRead.model_validate(supplier)


def association_query(workspace: UUID, supplier_id: UUID):
    return select(
        SupplierProduct.product_id, SupplierProduct.supplier_reference, SupplierProduct.lead_time_days,
        SupplierProduct.minimum_order_quantity, SupplierProduct.unit_cost, SupplierProduct.currency,
        Product.name.label("product_name"), Product.sku, Product.base_unit,
    ).join(Product, and_(Product.workspace_id == SupplierProduct.workspace_id, Product.id == SupplierProduct.product_id)
           ).where(SupplierProduct.workspace_id == workspace, SupplierProduct.supplier_id == supplier_id)


def associations(db: Session, workspace: UUID, supplier_id: UUID, params: ListParams) -> Page[AssociationRead]:
    supplier_for(db, workspace, supplier_id)
    query = association_query(workspace, supplier_id)
    if params.q:
        query = query.where(or_(Product.name.icontains(params.q, autoescape=True),
                                Product.sku.icontains(params.q, autoescape=True),
                                SupplierProduct.supplier_reference.icontains(params.q, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(func.lower(Product.name), Product.id)
                      .offset(params.offset).limit(params.page_size)).mappings()
    return Page[AssociationRead](items=[AssociationRead.model_validate(row) for row in rows],
                                 page=params.page, page_size=params.page_size, total=total or 0)


def save_association(
    db: Session, workspace: UUID, supplier_id: UUID, product_id: UUID, data: AssociationInput,
) -> AssociationRead:
    with catalog_write(db):
        active_supplier(db, workspace, supplier_id)
        product = lock_product(db, workspace, product_id)
        if not product.is_active:
            raise HTTPException(409, "Archived products cannot be used for new orders or terms.")
        association = db.get(SupplierProduct, (workspace, supplier_id, product_id))
        if association is None:
            association = SupplierProduct(workspace_id=workspace, supplier_id=supplier_id, product_id=product_id)
            db.add(association)
        values = data.model_dump()
        if data.unit_cost is not None:
            values["unit_cost"] = Decimal(data.unit_cost)
        for field, value in values.items():
            setattr(association, field, value)
        db.flush()
        row = db.execute(association_query(workspace, supplier_id)
                         .where(SupplierProduct.product_id == product_id)).mappings().one()
        return AssociationRead.model_validate(row)


def delete_association(db: Session, workspace: UUID, supplier_id: UUID, product_id: UUID) -> None:
    with catalog_write(db):
        supplier_for(db, workspace, supplier_id, lock=True)
        association = db.get(SupplierProduct, (workspace, supplier_id, product_id))
        if association is None:
            raise HTTPException(404, "Supplier product association not found.")
        db.delete(association)
