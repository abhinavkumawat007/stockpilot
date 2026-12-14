from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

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
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Accept", "Content-Type", "Authorization"],
)
app.include_router(api_router)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(HTTPException, http_error_handler)
app.add_exception_handler(SQLAlchemyError, unexpected_error_handler)
app.add_exception_handler(Exception, unexpected_error_handler)
