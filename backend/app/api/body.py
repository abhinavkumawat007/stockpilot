from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import PRIVATE_CACHE_CONTROL

DEFAULT_BODY_LIMIT = 32_768
SIMULATION_BODY_LIMIT = 8_192
CSV_IMPORT_BODY_LIMIT = 1_048_576
BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
ROUTE_BODY_LIMITS = {
    "/api/v1/sales/imports/preview": CSV_IMPORT_BODY_LIMIT,
    "/api/v1/sales/imports/commit": CSV_IMPORT_BODY_LIMIT,
    "/api/v1/replenishment/simulations": SIMULATION_BODY_LIMIT,
}


def limit_for_path(path: str) -> int:
    normalized = path.rstrip("/") or "/"
    return ROUTE_BODY_LIMITS.get(normalized, DEFAULT_BODY_LIMIT)


def parse_content_length(headers: list[tuple[bytes, bytes]]) -> int | None:
    values = [value.decode("latin-1").strip() for key, value in headers if key.lower() == b"content-length"]
    if not values:
        return None
    if len(set(values)) > 1:
        raise ValueError("Conflicting Content-Length headers.")
    raw = values[0]
    if not raw.isascii() or not raw.isdigit():
        raise ValueError("Malformed Content-Length header.")
    return int(raw)


class BodySizeLimitMiddleware:
    """Pure ASGI middleware enforcing request body limits before FastAPI parses JSON."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in BODY_METHODS:
            await self.app(scope, receive, send)
            return

        headers = scope.get("headers", [])
        header_names = {key.lower() for key, _ in headers}
        if b"content-length" in header_names and b"transfer-encoding" in header_names:
            response = JSONResponse(
                status_code=400,
                content={"detail": "Invalid request."},
                headers={"Cache-Control": PRIVATE_CACHE_CONTROL},
            )
            await response(scope, receive, send)
            return

        limit = limit_for_path(scope.get("path", "/"))
        try:
            declared = parse_content_length(headers)
        except ValueError:
            response = JSONResponse(
                status_code=400,
                content={"detail": "Invalid request."},
                headers={"Cache-Control": PRIVATE_CACHE_CONTROL},
            )
            await response(scope, receive, send)
            return

        if declared is not None and declared > limit:
            response = JSONResponse(
                status_code=413,
                content={"detail": "Request is too large."},
                headers={"Cache-Control": PRIVATE_CACHE_CONTROL},
            )
            await response(scope, receive, send)
            return

        body = bytearray()
        while True:
            message: Message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > limit:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request is too large."},
                    headers={"Cache-Control": PRIVATE_CACHE_CONTROL},
                )
                await response(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        replayed = False

        async def replay_receive() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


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
