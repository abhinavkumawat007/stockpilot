from fastapi.testclient import TestClient

from app import main
from app.api.v1 import system

client = TestClient(main.app)


def test_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert "strict-transport-security" not in response.headers


def test_ready_success(monkeypatch):
    monkeypatch.setattr(system, "check_database", lambda: None)
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json()["database"] == "connected"


def test_ready_failure(monkeypatch):
    def fail():
        raise RuntimeError("private connection information")
    monkeypatch.setattr(system, "check_database", fail)
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert "private" not in response.text


def test_cors_allowed():
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_cors_disallowed():
    response = client.get("/api/v1/health", headers={"Origin": "https://untrusted.example"})
    assert "access-control-allow-origin" not in response.headers


def test_documented_endpoints_only():
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {"/api/v1/" + path for path in (
        "health", "ready", "workspace", "categories", "categories/{category_id}",
        "products", "products/{product_id}", "products/{product_id}/archive", "products/{product_id}/restore",
        "movements", "movements/{movement_id}", "products/{product_id}/movements", "products/{product_id}/opening-stock",
        "suppliers", "suppliers/{supplier_id}", "suppliers/{supplier_id}/archive", "suppliers/{supplier_id}/restore",
        "suppliers/{supplier_id}/products", "suppliers/{supplier_id}/products/{product_id}",
        "purchase-orders", "purchase-orders/{order_id}", "purchase-orders/{order_id}/submit",
        "purchase-orders/{order_id}/cancel", "purchase-orders/{order_id}/receipts",
        "dashboard/overview", "replenishment/readiness", "replenishment/policies", "replenishment/inbound", "replenishment/recommendations",
        "replenishment/exposure", "replenishment/simulations", "forecasts", "forecasts/readiness", "sales", "sales/imports/preview", "sales/imports/commit",
        "sales/imports/{import_id}", "sales/{product_id}/{business_date}/revisions",
        "sales/{product_id}/{business_date}/corrections",
    )}
    for path, methods in paths.items():
        for operation in methods.values():
            assert bool(operation.get("security")) == (path not in {"/api/v1/health", "/api/v1/ready"})
    assert "503" in paths["/api/v1/ready"]["get"]["responses"]
    assert client.get("/api/v1/inventory").status_code == 404


def test_catalog_preflight_accepts_configured_origin():
    for method in ("POST", "PATCH", "DELETE"):
        response = client.options("/api/v1/categories", headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "authorization,content-type",
        })
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_validation_and_server_errors_do_not_expose_values():
    from fastapi import FastAPI

    isolated = FastAPI(exception_handlers=main.app.exception_handlers)

    @isolated.get("/test")
    def probe(value: int):
        raise RuntimeError("private connection information")

    with TestClient(isolated, raise_server_exceptions=False) as test_client:
        invalid = test_client.get("/test?value=private")
        assert invalid.status_code == 422
        assert invalid.json() == {"detail": "Invalid request."}
        failed = test_client.get("/test?value=1")
        assert failed.status_code == 500
        assert failed.json() == {"detail": "Internal server error."}
