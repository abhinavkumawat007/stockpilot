from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ValidationError

from app.api.dependencies import AuthenticatedWorkspace, CurrentUserId, DatabaseSession, private_cache_policy
from app.schemas.catalog import ErrorResponse, ListParams, Page
from app.schemas.sales import (BusinessDate, CsvCommit, CsvUpload, ImportPreview, ImportRead, ManualSale,
                               MAX_ENTRY_BODY_BYTES, MAX_IMPORT_BODY_BYTES, SaleCorrection, SalesListParams, SalesRead)
from app.services import sales, sales_imports


router = APIRouter(prefix="/sales", tags=["sales"], dependencies=[Depends(private_cache_policy)], responses={
    401: {"model": ErrorResponse, "description": "Authentication required"},
    404: {"model": ErrorResponse, "description": "Resource not found in workspace"},
    409: {"model": ErrorResponse, "description": "Sales conflict"},
    422: {"model": ErrorResponse, "description": "Invalid request"},
    413: {"model": ErrorResponse, "description": "Request too large"},
})


async def bounded_input[T: BaseModel](request: Request, model: type[T], limit: int) -> T:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "Send JSON.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, "Request is too large.")
        body.extend(chunk)
    try:
        return model.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid request.") from None


async def manual_input(request: Request) -> ManualSale:
    return await bounded_input(request, ManualSale, MAX_ENTRY_BODY_BYTES)


async def correction_input(request: Request) -> SaleCorrection:
    return await bounded_input(request, SaleCorrection, MAX_ENTRY_BODY_BYTES)


async def preview_input(request: Request) -> CsvUpload:
    return await bounded_input(request, CsvUpload, MAX_IMPORT_BODY_BYTES)


async def commit_input(request: Request) -> CsvCommit:
    return await bounded_input(request, CsvCommit, MAX_IMPORT_BODY_BYTES)


def body_schema(model):
    return {"requestBody": {"required": True, "content": {"application/json": {"schema": model.model_json_schema()}}}}


@router.get("")
def history(db: DatabaseSession, current: AuthenticatedWorkspace, params: Annotated[SalesListParams, Query()]) -> Page[SalesRead]:
    return sales.list_sales(db, current.id, params)


@router.post("", status_code=201, openapi_extra=body_schema(ManualSale))
def manual(db: DatabaseSession, current: AuthenticatedWorkspace, subject: CurrentUserId,
           data: Annotated[ManualSale, Depends(manual_input)]) -> SalesRead:
    return sales.manual_sale(db, current.id, subject, data)


@router.post("/imports/preview", openapi_extra=body_schema(CsvUpload))
def preview(db: DatabaseSession, current: AuthenticatedWorkspace, data: Annotated[CsvUpload, Depends(preview_input)]) -> ImportPreview:
    return sales_imports.preview_import(db, current.id, data)


@router.post("/imports/commit", status_code=201, openapi_extra=body_schema(CsvCommit))
def commit(db: DatabaseSession, current: AuthenticatedWorkspace, subject: CurrentUserId,
           data: Annotated[CsvCommit, Depends(commit_input)]) -> ImportRead:
    return sales_imports.commit_import(db, current.id, subject, data)


@router.get("/imports/{import_id}")
def import_detail(import_id: UUID, db: DatabaseSession, current: AuthenticatedWorkspace) -> ImportRead:
    return sales_imports.get_import(db, current.id, import_id)


@router.get("/{product_id}/{business_date}/revisions")
def revisions(product_id: UUID, business_date: BusinessDate, db: DatabaseSession, current: AuthenticatedWorkspace,
              params: Annotated[ListParams, Query()]) -> Page[SalesRead]:
    return sales.revision_history(db, current.id, product_id, business_date, params)


@router.post("/{product_id}/{business_date}/corrections", status_code=201, openapi_extra=body_schema(SaleCorrection))
def correction(product_id: UUID, business_date: BusinessDate, db: DatabaseSession, current: AuthenticatedWorkspace,
               subject: CurrentUserId, data: Annotated[SaleCorrection, Depends(correction_input)]) -> SalesRead:
    return sales.correct_sale(db, current.id, subject, product_id, business_date, data)
