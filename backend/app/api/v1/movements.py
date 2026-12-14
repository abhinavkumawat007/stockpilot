from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import AuthenticatedWorkspace, CurrentUserId, DatabaseSession, private_cache_policy
from app.schemas.catalog import ErrorResponse, Page
from app.schemas.movements import MovementCreate, MovementHistoryItem, MovementListParams, MovementPosted, OpeningStock
from app.services import movements

router = APIRouter(
    tags=["stock movements"], dependencies=[Depends(private_cache_policy)],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        422: {"model": ErrorResponse, "description": "Invalid request"},
        503: {"model": ErrorResponse, "description": "Identity verification unavailable"},
    },
)
not_found = {404: {"model": ErrorResponse, "description": "Resource not found in workspace"}}
conflict = {409: {"model": ErrorResponse, "description": "Movement conflicts with existing inventory or posting key"}}
Params = Annotated[MovementListParams, Query()]


@router.get("/movements")
def history(db: DatabaseSession, current: AuthenticatedWorkspace, params: Params) -> Page[MovementHistoryItem]:
    return movements.list_movements(db, current.id, params)


@router.get("/movements/{movement_id}", responses=not_found)
def movement(movement_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> MovementHistoryItem:
    return movements.get_movement(db, current.id, movement_id)


@router.get("/products/{product_id}/movements", responses=not_found)
def product_history(
    product_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace, params: Params,
) -> Page[MovementHistoryItem]:
    if params.product_id is not None and params.product_id != product_id:
        raise HTTPException(422, "Product filter must match the requested product.")
    return movements.list_movements(db, current.id, params, product_id)


@router.post("/products/{product_id}/movements", status_code=201, responses=not_found | conflict)
def post(product_id: UUID, data: MovementCreate, db: DatabaseSession, subject: CurrentUserId) -> MovementPosted:
    return movements.post_movement(db, subject, product_id, data)


@router.post("/products/{product_id}/opening-stock", status_code=201, responses=not_found | conflict)
def open_stock(product_id: UUID, data: OpeningStock, db: DatabaseSession, subject: CurrentUserId) -> MovementPosted:
    return movements.post_movement(db, subject, product_id, data)
