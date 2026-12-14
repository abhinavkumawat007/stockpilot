from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import AuthenticatedWorkspace, CurrentUserId, DatabaseSession, private_cache_policy
from app.schemas.catalog import ErrorResponse, ListParams, Page
from app.schemas.purchasing import (
    AssociationInput, AssociationRead, OrderDraft, OrderList, OrderRead, OrderSummary, ReceiptCreate, ReceiptRead,
    SupplierCreate, SupplierList, SupplierPatch, SupplierRead,
)
from app.services import purchasing, suppliers

router = APIRouter(
    dependencies=[Depends(private_cache_policy)],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        404: {"model": ErrorResponse, "description": "Resource not found in workspace"},
        409: {"model": ErrorResponse, "description": "Conflict with existing inventory or purchasing state"},
        422: {"model": ErrorResponse, "description": "Invalid request"},
        503: {"model": ErrorResponse, "description": "Identity verification unavailable"},
    },
)


@router.get("/suppliers", tags=["suppliers"])
def list_suppliers(
    db: DatabaseSession, current: AuthenticatedWorkspace, params: Annotated[SupplierList, Query()],
) -> Page[SupplierRead]:
    return suppliers.list_suppliers(db, current.id, params)


@router.post("/suppliers", status_code=201, tags=["suppliers"])
def create_supplier(data: SupplierCreate, db: DatabaseSession, current: AuthenticatedWorkspace) -> SupplierRead:
    return suppliers.save_supplier(db, current.id, data)


@router.get("/suppliers/{supplier_id}", tags=["suppliers"])
def get_supplier(supplier_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> SupplierRead:
    return SupplierRead.model_validate(suppliers.supplier_for(db, current.id, supplier_id))


@router.patch("/suppliers/{supplier_id}", tags=["suppliers"])
def patch_supplier(
    supplier_id: UUID, data: SupplierPatch, db: DatabaseSession, current: AuthenticatedWorkspace,
) -> SupplierRead:
    return suppliers.save_supplier(db, current.id, data, supplier_id)


@router.post("/suppliers/{supplier_id}/archive", tags=["suppliers"])
def archive_supplier(supplier_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> SupplierRead:
    return suppliers.set_active(db, current.id, supplier_id, False)


@router.post("/suppliers/{supplier_id}/restore", tags=["suppliers"])
def restore_supplier(supplier_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> SupplierRead:
    return suppliers.set_active(db, current.id, supplier_id, True)


@router.get("/suppliers/{supplier_id}/products", tags=["suppliers"])
def supplier_products(
    supplier_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace, params: Annotated[ListParams, Query()],
) -> Page[AssociationRead]:
    return suppliers.associations(db, current.id, supplier_id, params)


@router.patch("/suppliers/{supplier_id}/products/{product_id}", tags=["suppliers"])
def save_terms(
    supplier_id: UUID, product_id: UUID, data: AssociationInput, db: DatabaseSession, current: AuthenticatedWorkspace,
) -> AssociationRead:
    return suppliers.save_association(db, current.id, supplier_id, product_id, data)


@router.delete("/suppliers/{supplier_id}/products/{product_id}", status_code=204, tags=["suppliers"])
def delete_terms(supplier_id: UUID, product_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> None:
    suppliers.delete_association(db, current.id, supplier_id, product_id)


@router.get("/purchase-orders", tags=["purchase orders"])
def list_orders(
    db: DatabaseSession, current: AuthenticatedWorkspace, params: Annotated[OrderList, Query()],
) -> Page[OrderSummary]:
    return purchasing.list_orders(db, current.id, params)


@router.post("/purchase-orders", status_code=201, tags=["purchase orders"])
def create_order(data: OrderDraft, db: DatabaseSession, current: AuthenticatedWorkspace, actor: CurrentUserId) -> OrderRead:
    return purchasing.save_draft(db, current.id, actor, data)


@router.get("/purchase-orders/{order_id}", tags=["purchase orders"])
def get_order(order_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> OrderRead:
    return purchasing.get_order(db, current.id, order_id)


@router.patch("/purchase-orders/{order_id}", tags=["purchase orders"])
def patch_order(
    order_id: UUID, data: OrderDraft, db: DatabaseSession, current: AuthenticatedWorkspace, actor: CurrentUserId,
) -> OrderRead:
    return purchasing.save_draft(db, current.id, actor, data, order_id)


@router.post("/purchase-orders/{order_id}/submit", tags=["purchase orders"])
def submit_order(order_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace, actor: CurrentUserId) -> OrderRead:
    return purchasing.submit_order(db, current.id, actor, order_id)


@router.post("/purchase-orders/{order_id}/cancel", tags=["purchase orders"])
def cancel_order(order_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace, actor: CurrentUserId) -> OrderRead:
    return purchasing.cancel_order(db, current.id, actor, order_id)


@router.get("/purchase-orders/{order_id}/receipts", tags=["purchase orders"])
def list_receipts(
    order_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace, params: Annotated[ListParams, Query()],
) -> Page[ReceiptRead]:
    return purchasing.list_receipts(db, current.id, order_id, params)


@router.post("/purchase-orders/{order_id}/receipts", status_code=201, tags=["purchase orders"])
def receive_order(order_id: UUID, data: ReceiptCreate, db: DatabaseSession, actor: CurrentUserId) -> ReceiptRead:
    return purchasing.receive_order(db, actor, order_id, data)
