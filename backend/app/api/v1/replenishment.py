from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.dependencies import DatabaseSession, private_cache_policy
from app.core.auth import get_es256_user
from app.schemas.catalog import ErrorResponse
from app.schemas.replenishment import PlanningReadiness, ReadinessParams
from app.services.replenishment import get_readiness


router = APIRouter(prefix="/replenishment", tags=["replenishment"],
                   dependencies=[Depends(private_cache_policy)])


@router.get("/readiness", responses={code: {"model": ErrorResponse} for code in (401, 404, 422, 503)})
def readiness(
    request: Request, db: DatabaseSession, subject: Annotated[UUID, Depends(get_es256_user)],
    params: Annotated[ReadinessParams, Query()],
) -> PlanningReadiness:
    if len(request.query_params.getlist("product_id")) != 1:
        raise HTTPException(422, "Invalid request.")
    return get_readiness(db, subject, params.product_id)
