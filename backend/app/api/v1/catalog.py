from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import AuthenticatedWorkspace, CurrentUserId, DatabaseSession, private_cache_policy
from app.schemas.catalog import (
    CategoryCreate, CategoryPatch, CategoryRead, ErrorResponse, ListParams, Page,
    ProductArchive, ProductCreate, ProductDelete, ProductDeletionResult, ProductListParams, ProductPatch, ProductRead, WorkspaceRead,
)
from app.services import catalog


router = APIRouter(
    dependencies=[Depends(private_cache_policy)],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        422: {"model": ErrorResponse, "description": "Invalid request"},
        503: {"model": ErrorResponse, "description": "Identity verification unavailable"},
    },
)
not_found = {404: {"model": ErrorResponse, "description": "Resource not found in workspace"}}
conflict = {409: {"model": ErrorResponse, "description": "Catalog conflict"}}


@router.get("/workspace", tags=["workspace"])
def workspace(current: AuthenticatedWorkspace) -> WorkspaceRead:
    return current


@router.get("/categories", tags=["categories"])
def categories(
    db: DatabaseSession, current: AuthenticatedWorkspace, params: Annotated[ListParams, Query()],
) -> Page[CategoryRead]:
    return catalog.list_categories(db, current.id, params)


@router.post("/categories", tags=["categories"], status_code=201, responses=conflict)
def create_category(data: CategoryCreate, db: DatabaseSession, current: AuthenticatedWorkspace) -> CategoryRead:
    return catalog.create_category(db, current.id, data)


@router.get("/categories/{category_id}", tags=["categories"], responses=not_found)
def category(category_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> CategoryRead:
    return catalog.get_category(db, current.id, category_id)


@router.patch("/categories/{category_id}", tags=["categories"], responses=not_found | conflict)
def update_category(
    category_id: UUID, data: CategoryPatch, db: DatabaseSession, current: AuthenticatedWorkspace,
) -> CategoryRead:
    return catalog.update_category(db, current.id, category_id, data)


@router.delete("/categories/{category_id}", tags=["categories"], status_code=204, responses=not_found | conflict)
def delete_category(category_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> None:
    catalog.delete_category(db, current.id, category_id)


@router.get("/products", tags=["products"])
def products(
    db: DatabaseSession, current: AuthenticatedWorkspace, params: Annotated[ProductListParams, Query()],
) -> Page[ProductRead]:
    return catalog.list_products(db, current.id, params)


@router.post("/products", tags=["products"], status_code=201, responses=not_found | conflict)
def create_product(data: ProductCreate, db: DatabaseSession, current: AuthenticatedWorkspace) -> ProductRead:
    return catalog.create_product(db, current.id, data)


@router.get("/products/{product_id}", tags=["products"], responses=not_found)
def product(product_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> ProductRead:
    return catalog.get_product(db, current.id, product_id)


@router.patch("/products/{product_id}", tags=["products"], responses=not_found | conflict)
def update_product(
    product_id: UUID, data: ProductPatch, db: DatabaseSession, current: AuthenticatedWorkspace,
) -> ProductRead:
    return catalog.update_product(db, current.id, product_id, data)


@router.delete("/products/{product_id}", tags=["products"], responses=not_found | conflict)
def delete_product(
    product_id: UUID, data: ProductDelete, db: DatabaseSession, current: AuthenticatedWorkspace, actor: CurrentUserId,
) -> ProductDeletionResult:
    return catalog.delete_product(
        db, current.id, product_id, actor, data.sku,
        acknowledge_unknown_stock=data.acknowledge_unknown_stock,
    )


@router.post("/products/{product_id}/archive", tags=["products"], responses=not_found | conflict)
def archive_product(
    product_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace,
    data: ProductArchive | None = None,
) -> ProductRead:
    return catalog.set_product_active(
        db, current.id, product_id, active=False,
        acknowledge_unknown_stock=data.acknowledge_unknown_stock if data is not None else False,
    )


@router.post("/products/{product_id}/restore", tags=["products"], responses=not_found)
def restore_product(product_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> ProductRead:
    return catalog.set_product_active(db, current.id, product_id, active=True)
