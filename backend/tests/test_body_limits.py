import asyncio
import json

import pytest
from fastapi import FastAPI, Request

from app.api.body import (
    BodySizeLimitMiddleware,
    CSV_IMPORT_BODY_LIMIT,
    DEFAULT_BODY_LIMIT,
    SIMULATION_BODY_LIMIT,
)
from app.main import app as live_app
from fastapi.testclient import TestClient


def make_probe_app() -> FastAPI:
    probe = FastAPI()
    probe.add_middleware(BodySizeLimitMiddleware)

    @probe.post("/api/v1/categories")
    @probe.post("/api/v1/replenishment/simulations")
    @probe.post("/api/v1/sales/imports/preview")
    @probe.post("/api/v1/sales/imports/commit")
    async def echo(request: Request):
        raw = await request.body()
        return {"bytes": len(raw)}

    return probe


@pytest.mark.parametrize("path,limit", [
    ("/api/v1/categories", DEFAULT_BODY_LIMIT),
    ("/api/v1/replenishment/simulations", SIMULATION_BODY_LIMIT),
    ("/api/v1/sales/imports/preview", CSV_IMPORT_BODY_LIMIT),
    ("/api/v1/sales/imports/commit", CSV_IMPORT_BODY_LIMIT),
])
def test_body_limit_accepts_exact_and_rejects_over_limit(path, limit):
    with TestClient(make_probe_app()) as client:
        ok = client.post(path, content=b"a" * limit, headers={"Content-Type": "application/json"})
        assert ok.status_code == 200 and ok.json() == {"bytes": limit}

        over = client.post(path, content=b"a" * (limit + 1), headers={"Content-Type": "application/json"})
        assert over.status_code == 413
        assert over.json() == {"detail": "Request is too large."}
        assert over.headers["cache-control"] == "private, no-store"


def test_rejects_oversized_declared_length_and_malformed_or_conflicting_headers():
    async def run(headers: list[tuple[bytes, bytes]], chunks: list[bytes]):
        messages = []
        sent = False
        app = make_probe_app()
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/api/v1/categories",
            "raw_path": b"/api/v1/categories",
            "query_string": b"",
            "headers": headers,
        }
        idx = 0

        async def receive():
            nonlocal idx
            if idx < len(chunks):
                chunk = chunks[idx]
                idx += 1
                return {"type": "http.request", "body": chunk, "more_body": idx < len(chunks)}
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            nonlocal sent
            sent = True
            messages.append(message)

        await app(scope, receive, send)
        return messages

    # Declared Content-Length over limit rejects immediately without consuming body.
    msgs = asyncio.run(run([(b"content-length", str(DEFAULT_BODY_LIMIT + 10).encode())], []))
    assert msgs[0]["status"] == 413

    # Malformed Content-Length rejected with 400.
    msgs = asyncio.run(run([(b"content-length", b"not-a-number")], [b"{}"]))
    assert msgs[0]["status"] == 400

    # Conflicting Content-Length headers rejected with 400.
    msgs = asyncio.run(run([(b"content-length", b"10"), (b"content-length", b"20")], [b"{}"]))
    assert msgs[0]["status"] == 400

    # Missing Content-Length (chunked) enforces limit during streaming.
    msgs = asyncio.run(run([], [b"x" * 20_000, b"x" * 20_000]))
    assert msgs[0]["status"] == 413
    assert json.loads(msgs[1]["body"]) == {"detail": "Request is too large."}

    # Conflicting Content-Length + Transfer-Encoding is rejected before reading the body.
    received_called = False

    async def fail_receive():
        nonlocal received_called
        received_called = True
        return {"type": "http.request", "body": b"{}", "more_body": False}

    ambiguous_messages = []

    async def collect_send(message):
        ambiguous_messages.append(message)

    ambiguous_scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/categories",
        "raw_path": b"/api/v1/categories",
        "query_string": b"",
        "headers": [(b"content-length", b"2"), (b"transfer-encoding", b"chunked")],
    }
    asyncio.run(make_probe_app()(ambiguous_scope, fail_receive, collect_send))
    assert not received_called
    assert ambiguous_messages[0]["status"] == 400
    assert json.loads(ambiguous_messages[1]["body"]) == {"detail": "Invalid request."}
    assert (b"cache-control", b"private, no-store") in ambiguous_messages[0]["headers"]

    # Chunked request without Content-Length within limit remains supported.
    msgs = asyncio.run(run([(b"transfer-encoding", b"chunked")], [b'{"a":', b'1}']))
    assert msgs[0]["status"] == 200
    assert json.loads(msgs[1]["body"]) == {"bytes": 7}


def test_live_app_enforces_direct_body_limit_without_auth():
    with TestClient(live_app) as client:
        for path in ("/api/v1/categories", "/api/v1/products", "/api/v1/suppliers", "/api/v1/purchase-orders"):
            response = client.post(
                path,
                content=b"{" + b" " * DEFAULT_BODY_LIMIT + b"}",
                headers={"Content-Type": "application/json"},
            )
            assert response.status_code == 413
            assert response.json() == {"detail": "Request is too large."}
