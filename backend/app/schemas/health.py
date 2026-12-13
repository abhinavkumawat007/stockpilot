from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["stockpilot-api"] = "stockpilot-api"
    version: str


class ReadyResponse(BaseModel):
    status: Literal["ok"] = "ok"
    database: Literal["connected"] = "connected"


class UnavailableResponse(BaseModel):
    status: Literal["unavailable"] = "unavailable"
    database: Literal["unavailable"] = "unavailable"
