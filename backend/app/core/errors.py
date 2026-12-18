import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)
PRIVATE_CACHE_CONTROL = "private, no-store"


async def validation_error_handler(
    _request: Request, _exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": "Invalid request."},
                        headers={"Cache-Control": PRIVATE_CACHE_CONTROL})


async def http_error_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code, content={"detail": exc.detail},
        headers={**(exc.headers or {}), "Cache-Control": PRIVATE_CACHE_CONTROL},
    )


async def unexpected_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled request failure (%s)", type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."},
                        headers={"Cache-Control": PRIVATE_CACHE_CONTROL})
