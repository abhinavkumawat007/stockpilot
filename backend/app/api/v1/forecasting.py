from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.core.auth import get_es256_user
from app.api.dependencies import CurrentUserId, DatabaseSession, private_cache_policy
from app.schemas.forecasting import (ChallengerUnavailable, ForecastParams, ForecastReadiness,
                                     ForecastReadinessParams, ForecastResponse, ForecastSnapshot)
from app.schemas.catalog import ErrorResponse
from app.services.forecasting import get_forecast, get_readiness


router = APIRouter(
    tags=["forecasts"],
    dependencies=[Depends(private_cache_policy)],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        404: {"model": ErrorResponse, "description": "Product not found in workspace"},
        422: {"model": ErrorResponse, "description": "Invalid request"},
        503: {"model": ErrorResponse, "description": "Identity verification unavailable"},
    },
)


@router.get("/forecasts/readiness")
def readiness(
    db: DatabaseSession, subject: CurrentUserId, params: Annotated[ForecastReadinessParams, Query()],
) -> ForecastReadiness:
    return get_readiness(db, subject, params.product_id, params.forecast_origin)


@router.get("/forecasts")
def forecast(
    request: Request, db: DatabaseSession, subject: Annotated[UUID, Depends(get_es256_user)],
    params: Annotated[ForecastParams, Query()],
) -> ForecastSnapshot | ForecastResponse | ChallengerUnavailable:
    if any(len(request.query_params.getlist(key)) > 1 for key in ForecastParams.model_fields):
        raise HTTPException(422, "Invalid request.")
    return get_forecast(db, subject, params.product_id, params.forecast_origin, params.strategy,
                        include_history=params.include_history == "true")
