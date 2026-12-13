import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.database import check_database
from app.schemas.health import HealthResponse, ReadyResponse, UnavailableResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["system"])


@router.get("/health")
def health(request: Request) -> HealthResponse:
    return HealthResponse(version=request.app.version)


@router.get("/ready", response_model=ReadyResponse, responses={503: {"model": UnavailableResponse}})
def ready() -> ReadyResponse | JSONResponse:
    try:
        check_database()
    except Exception:
        logger.warning("Database readiness check failed")
        return JSONResponse(status_code=503, content=UnavailableResponse().model_dump())
    return ReadyResponse()
