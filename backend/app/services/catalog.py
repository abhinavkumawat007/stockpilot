from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import CatalogConflict
from app.models import (
    Category, DailySalesObservation, InventoryBalance, Product, PurchaseOrder, PurchaseOrderItem,
    PurchaseReceiptItem, ReplenishmentPolicy, StockMovement, SupplierProduct,
)
from app.models.inventory import ProductDeletion
from app.schemas.catalog import (
    CategoryCreate, CategoryPatch, CategoryRead, ListParams, Page,
    ProductCreate, ProductDeletionResult, ProductListParams, ProductPatch, ProductRead,
)


@contextmanager
def catalog_write(db: Session, *, deleting_category: bool = False) -> Iterator[None]:
    try:
        yield
        db.commit()
    except IntegrityError as error:
        db.rollback()
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint == "uq_categories_workspace_name":
            raise HTTPException(409, "A category with this name already exists.") from None
        if constraint == "uq_products_workspace_sku":
            raise HTTPException(409, "A product with this SKU already exists.") from None
        if constraint == "uq_suppliers_workspace_name":
            raise HTTPException(409, "A supplier with this name already exists.") from None
        if constraint == "uq_purchase_orders_reference":
            raise HTTPException(409, "A purchase order with this reference already exists.") from None
        if constraint == "fk_products_workspace_category":
            if deleting_category:
                raise HTTPException(409, "Category is in use by a product.") from None
            raise HTTPException(404, "Category not found.") from None
        raise
    except Exception:
        db.rollback()
        raise


def _category(db: Session, workspace_id: UUID, category_id: UUID, *, lock: bool = False) -> Category:
    query = select(Category).where(Category.workspace_id == workspace_id, Category.id == category_id)
    category = db.scalar(query.with_for_update() if lock else query)
    if category is None:
        raise HTTPException(404, "Category not found.")
    return category


def list_categories(db: Session, workspace_id: UUID, params: ListParams) -> Page[CategoryRead]:
    filters = [Category.workspace_id == workspace_id]
    if params.q:
        filters.append(Category.name.icontains(params.q, autoescape=True))
    total = db.scalar(select(func.count()).select_from(Category).where(*filters))
    records = db.scalars(
        select(Category).where(*filters)
        .order_by(func.lower(Category.name), Category.id)
        .offset(params.offset).limit(params.page_size)
    )
    return Page[CategoryRead](
        items=[CategoryRead.model_validate(row) for row in records],
        page=params.page, page_size=params.page_size, total=total or 0,
    )


def get_category(db: Session, workspace_id: UUID, category_id: UUID) -> CategoryRead:
    return CategoryRead.model_validate(_category(db, workspace_id, category_id))


def create_category(db: Session, workspace_id: UUID, data: CategoryCreate) -> CategoryRead:
    with catalog_write(db):
        category = Category(workspace_id=workspace_id, **data.model_dump())
        db.add(category)
        db.flush()
        result = CategoryRead.model_validate(category)
    return result


def update_category(db: Session, workspace_id: UUID, category_id: UUID, data: CategoryPatch) -> CategoryRead:
    with catalog_write(db):
        category = _category(db, workspace_id, category_id, lock=True)
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(category, key, value)
        db.flush()
        result = CategoryRead.model_validate(category)
    return result


def delete_category(db: Session, workspace_id: UUID, category_id: UUID) -> None:
    with catalog_write(db, deleting_category=True):
        db.delete(_category(db, workspace_id, category_id, lock=True))


# Each side of the projection carries the workspace key, including the nullable balance join.
def _product_read_query(workspace_id: UUID):
    return (
        select(
            Product.id, Product.category_id, Category.name.label("category_name"),
            Product.sku, Product.name, Product.description, Product.base_unit,
            Product.unit_cost, Product.currency, Product.reorder_threshold,
            Product.is_active, InventoryBalance.on_hand, Product.created_at, Product.updated_at,
        )
        .select_from(Product)
        .join(Category, and_(Category.workspace_id == Product.workspace_id, Category.id == Product.category_id))
        .outerjoin(
            InventoryBalance,
            and_(InventoryBalance.workspace_id == Product.workspace_id, InventoryBalance.product_id == Product.id),
        )
        .where(Product.workspace_id == workspace_id)
    )


def list_products(db: Session, workspace_id: UUID, params: ProductListParams) -> Page[ProductRead]:
    filters = [Product.workspace_id == workspace_id, Product.in_catalog()]
    if params.q:
        filters.append(or_(
            Product.name.icontains(params.q, autoescape=True),
            Product.sku.icontains(params.q, autoescape=True),
        ))
    if params.category_id is not None:
        filters.append(Product.category_id == params.category_id)
    if params.status != "all":
        filters.append(Product.is_active.is_(params.status == "active"))

    sort = {
        "name": func.lower(Product.name),
        "sku": func.lower(Product.sku),
        "created_at": Product.created_at,
        "updated_at": Product.updated_at,
    }[params.sort_by]
    order = sort.desc() if params.sort_direction == "desc" else sort.asc()
    total = db.scalar(select(func.count()).select_from(Product).where(*filters))
    rows = db.execute(
        _product_read_query(workspace_id).where(*filters[1:])
        .order_by(order, Product.id).offset(params.offset).limit(params.page_size)
    ).mappings()
    return Page[ProductRead](
        items=[ProductRead.model_validate(row) for row in rows],
        page=params.page, page_size=params.page_size, total=total or 0,
    )


def get_product(db: Session, workspace_id: UUID, product_id: UUID) -> ProductRead:
    row = db.execute(_product_read_query(workspace_id).where(Product.id == product_id, Product.in_catalog())).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "Product not found.")
    return ProductRead.model_validate(row)


def lock_product(db: Session, workspace_id: UUID, product_id: UUID) -> Product:
    product = db.scalar(select(Product).where(Product.workspace_id == workspace_id, Product.id == product_id)
                        .with_for_update())
    # A separate statement sees a deletion that committed while this lock waited.
    if product is None or (not product.is_active and db.get(ProductDeletion, (workspace_id, product_id))):
        raise HTTPException(404, "Product not found.")
    return product


def _decimal_cost(changes: dict) -> None:
    if changes.get("unit_cost") is not None:
        changes["unit_cost"] = Decimal(changes["unit_cost"])


def create_product(db: Session, workspace_id: UUID, data: ProductCreate) -> ProductRead:
    with catalog_write(db):
        _category(db, workspace_id, data.category_id)
        values = data.model_dump()
        _decimal_cost(values)
        product = Product(workspace_id=workspace_id, **values)
        db.add(product)
        db.flush()
        result = get_product(db, workspace_id, product.id)
    return result


def update_product(db: Session, workspace_id: UUID, product_id: UUID, data: ProductPatch) -> ProductRead:
    with catalog_write(db):
        product = lock_product(db, workspace_id, product_id)
        changes = data.model_dump(exclude_unset=True)
        if "category_id" in changes:
            _category(db, workspace_id, changes["category_id"])
        if "base_unit" in changes and changes["base_unit"] != product.base_unit:
            has_balance = select(InventoryBalance).where(
                InventoryBalance.workspace_id == workspace_id, InventoryBalance.product_id == product_id
            ).exists()
            has_movements = select(StockMovement).where(
                StockMovement.workspace_id == workspace_id, StockMovement.product_id == product_id
            ).exists()
            has_orders = select(PurchaseOrderItem).where(
                PurchaseOrderItem.workspace_id == workspace_id, PurchaseOrderItem.product_id == product_id
            ).exists()
            has_sales = select(DailySalesObservation).where(
                DailySalesObservation.workspace_id == workspace_id, DailySalesObservation.product_id == product_id
            ).exists()
            if db.scalar(select(has_orders)):
                raise HTTPException(409, "Base unit cannot change after a purchase order records it.")
            if db.scalar(select(or_(has_balance, has_movements))):
                raise HTTPException(409, "Base unit cannot change after inventory is recorded.")
            if db.scalar(select(has_sales)):
                raise HTTPException(409, "Base unit cannot change after sales are recorded.")
        cost = changes.get("unit_cost", product.unit_cost)
        currency = changes.get("currency", product.currency)
        if (cost is None) != (currency is None):
            raise HTTPException(422, "Invalid request.")
        _decimal_cost(changes)
        for key, value in changes.items():
            setattr(product, key, value)
        db.flush()
        result = get_product(db, workspace_id, product_id)
    return result


def _outstanding_po_exists(db: Session, workspace_id: UUID, product_id: UUID) -> bool:
    return bool(db.scalar(select(
        select(PurchaseOrderItem.id)
        .join(
            PurchaseOrder,
            and_(
                PurchaseOrder.workspace_id == PurchaseOrderItem.workspace_id,
                PurchaseOrder.id == PurchaseOrderItem.order_id,
            ),
        )
        .where(
            PurchaseOrderItem.workspace_id == workspace_id,
            PurchaseOrderItem.product_id == product_id,
            PurchaseOrder.status.in_(("draft", "ordered", "partially_received")),
            (PurchaseOrderItem.ordered_quantity - PurchaseOrderItem.received_quantity - PurchaseOrderItem.cancelled_quantity) > 0,
        )
        .exists()
    )))


def delete_product(
    db: Session, workspace_id: UUID, product_id: UUID, actor: UUID, sku: str,
    *, acknowledge_unknown_stock: bool = False,
) -> ProductDeletionResult:
    del actor  # Reserved for future audit logging; deletion no longer creates product_deletions rows.

    def scope(model):
        return and_(model.workspace_id == workspace_id, model.product_id == product_id)

    try:
        with catalog_write(db):
            product = lock_product(db, workspace_id, product_id)
            if product.sku != sku:
                raise CatalogConflict("SKU does not match. Refresh the product before deleting.", code="sku_mismatch")
            if _outstanding_po_exists(db, workspace_id, product_id):
                raise CatalogConflict(
                    "Resolve pending purchase orders before deleting this product.",
                    code="pending_purchase_orders", can_archive=False,
                )
            balance = db.get(InventoryBalance, (workspace_id, product_id), with_for_update=True)
            if balance is not None and balance.on_hand > 0:
                raise CatalogConflict(
                    "Cannot delete a product with positive stock. Reconcile inventory to zero first.",
                    code="positive_stock", can_archive=False,
                )
            has_protected = bool(db.scalar(select(or_(*(
                select(model).where(scope(model)).exists()
                for model in (
                    DailySalesObservation, StockMovement, PurchaseOrderItem,
                    PurchaseReceiptItem, ReplenishmentPolicy,
                )
            )))))
            if has_protected:
                raise CatalogConflict(
                    "Protected records prevent deletion. Archive this product instead.",
                    code="protected_records", can_archive=True,
                )
            has_suppliers = bool(db.scalar(select(select(SupplierProduct).where(scope(SupplierProduct)).exists())))
            if has_suppliers:
                raise CatalogConflict(
                    "Remove supplier links before deleting this product.",
                    code="supplier_links_exist", can_archive=True,
                )
            if balance is None and not acknowledge_unknown_stock:
                raise CatalogConflict(
                    "Inventory balance is unknown. Confirm unknown stock or initialize stock before deleting.",
                    code="unknown_stock_acknowledgement_required", can_archive=True,
                )
            if balance is not None:
                db.delete(balance)
            db.delete(product)
            result = ProductDeletionResult(outcome="permanent", ledger_retained=False)
        return result
    except IntegrityError as error:
        if getattr(error.orig, "sqlstate", None) == "23503":
            raise CatalogConflict(
                "Protected records prevent deletion. Archive this product instead.",
                code="protected_records", can_archive=True,
            ) from None
        raise


def set_product_active(
    db: Session, workspace_id: UUID, product_id: UUID, *, active: bool,
    acknowledge_unknown_stock: bool = False,
) -> ProductRead:
    with catalog_write(db):
        product = lock_product(db, workspace_id, product_id)
        if not active and product.is_active:
            if _outstanding_po_exists(db, workspace_id, product_id):
                raise CatalogConflict(
                    "Resolve pending purchase orders before archiving this product.",
                    code="pending_purchase_orders", can_archive=False,
                )
            balance = db.get(InventoryBalance, (workspace_id, product_id), with_for_update=True)
            if balance is not None and balance.on_hand > 0:
                raise CatalogConflict(
                    "Reconcile stock to zero before archiving this product.",
                    code="positive_stock", can_archive=False,
                )
            if balance is None and not acknowledge_unknown_stock:
                raise CatalogConflict(
                    "Inventory balance is unknown. Confirm unknown stock or initialize stock before archiving.",
                    code="unknown_stock_acknowledgement_required", can_archive=False,
                )
        product.is_active = active
        db.flush()
        result = get_product(db, workspace_id, product_id)
    return result
