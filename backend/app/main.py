from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.api.body import BodySizeLimitMiddleware
from app.api.v1.router import router as api_router
from app.core.config import get_settings
from app.core.errors import http_error_handler, unexpected_error_handler, validation_error_handler
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

app = FastAPI(
    title="StockPilot API",
    version="0.1.0",
    description="Authenticated inventory catalog and stock movements, with public service checks.",
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    if settings.environment == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


@app.middleware("http")
async def contain_unexpected_errors(request: Request, call_next):
    # Starlette's outer server-error handler also re-raises exceptions to the
    # ASGI server. Contain failures here so its error log cannot include inputs.
    try:
        return await call_next(request)
    except Exception as exc:
        return await unexpected_error_handler(request, exc)


app.add_middleware(BodySizeLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Accept", "Content-Type", "Authorization"],
)
app.include_router(api_router)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(HTTPException, http_error_handler)
app.add_exception_handler(SQLAlchemyError, unexpected_error_handler)
app.add_exception_handler(Exception, unexpected_error_handler)
