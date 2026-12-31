from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateSchema, DropSchema

from app.core.database import get_db
from app.main import app
from app.models import InventoryBalance, Product, StockMovement, Workspace

API = "/api/v1"
WORKSPACE = f"{API}/workspace"
CATEGORIES = f"{API}/categories"
PRODUCTS = f"{API}/products"


@pytest.fixture
def catalog_database(postgres):
    # Independent connections exercise real commits and races in a disposable schema.
    schema = "catalog_" + uuid4().hex
    with postgres.begin() as connection:
        connection.execute(CreateSchema(schema))
    engine = create_engine(
        postgres.url,
        connect_args={"options": f"-c search_path={schema} -c statement_timeout=10000 -c TimeZone=Asia/Kolkata"},
        hide_parameters=True,
    )
    backend = Path(__file__).resolve().parents[1]
    config = Config(str(backend / "alembic.ini"))
    config.set_main_option("script_location", str(backend / "migrations"))
    try:
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        yield engine
    finally:
        engine.dispose()
        with postgres.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))


@pytest.fixture
def catalog_clients(catalog_database, signed):
    factory = sessionmaker(bind=catalog_database)

    def isolated_sessions():
        with factory() as session:
            yield session

    def authorization(subject=None):
        credentials = signed(**({"sub": str(subject)} if subject is not None else {}))
        return {"Authorization": f"Bearer {credentials.credentials}"}

    app.dependency_overrides[get_db] = isolated_sessions
    try:
        with TestClient(app) as client:
            yield client, authorization, factory
    finally:
        app.dependency_overrides.pop(get_db, None)


def category(client, headers, name="Hardware"):
    response = client.post(CATEGORIES, headers=headers, json={"name": name})
    assert response.status_code == 201
    return response.json()


def product_body(category_key, **changes):
    return {"category_id": category_key, "sku": "P-001", "name": "Bolt", "base_unit": "each", **changes}


def product(client, headers, category_id, **changes):
    response = client.post(PRODUCTS, headers=headers, json=product_body(category_id, **changes))
    assert response.status_code == 201
    return response.json()


def test_catalog_rejects_unauthenticated_requests_without_provisioning(catalog_clients, signed):
    client, _, factory = catalog_clients
    identifier = uuid4()
    for method, path, data in [
        ("GET", WORKSPACE, None), ("GET", CATEGORIES, None), ("GET", PRODUCTS, None),
        ("POST", CATEGORIES, {"name": "Private"}), ("POST", PRODUCTS, product_body(str(identifier))),
        ("GET", f"{CATEGORIES}/{identifier}", None), ("PATCH", f"{CATEGORIES}/{identifier}", {"name": "Private"}),
        ("DELETE", f"{CATEGORIES}/{identifier}", None),
        ("GET", f"{PRODUCTS}/{identifier}", None), ("PATCH", f"{PRODUCTS}/{identifier}", {"name": "Private"}),
        ("POST", f"{PRODUCTS}/{identifier}/archive", None), ("POST", f"{PRODUCTS}/{identifier}/restore", None),
    ]:
        response = client.request(method, path, json=data)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
    wrong = signed(wrong_key=True)
    response = client.get(WORKSPACE, headers={"Authorization": f"Bearer {wrong.credentials}"})
    assert response.status_code == 401
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Workspace)) == 0


def test_workspace_is_owned_by_verified_subject(catalog_clients):
    client, auth, factory = catalog_clients
    first, second = uuid4(), uuid4()
    headers = auth(first)
    result = client.get(WORKSPACE, headers={**headers, "X-Owner-Subject": str(second)})
    assert result.status_code == 200
    assert "no-store" in result.headers["cache-control"]
    assert set(result.json()) == {"id", "created_at"}
    assert result.json()["created_at"].endswith("Z")
    assert client.get(WORKSPACE, headers=auth(first)).json() == result.json()
    other = client.get(WORKSPACE, headers=auth(second)).json()
    assert other["id"] != result.json()["id"]
    with factory() as session:
        assert session.get(Workspace, UUID(result.json()["id"])).owner_subject == first
        assert session.get(Workspace, UUID(other["id"])).owner_subject == second


def test_category_lifecycle_uniqueness_and_reference_conflict(catalog_clients):
    client, auth, _ = catalog_clients
    first, second = auth(), auth()
    original = category(client, first, " Hardware ")
    assert original["name"] == "Hardware"
    assert client.get(f"{CATEGORIES}/{original['id']}", headers=first).json() == original
    assert client.post(CATEGORIES, headers=first, json={"name": "hardware"}).status_code == 409
    assert category(client, second, "HARDWARE")["id"] != original["id"]
    other = category(client, first, "Lighting")
    url = f"{CATEGORIES}/{original['id']}"
    assert client.patch(url, headers=first, json={"name": "LIGHTING"}).status_code == 409
    updated = client.patch(url, headers=first, json={"description": "Fasteners"}).json()
    assert updated["description"] == "Fasteners"
    assert updated["updated_at"] > original["updated_at"]
    page = client.get(CATEGORIES, headers=first, params={"q": "liGh", "page_size": 1}).json()
    assert (page["total"], page["page"], page["page_size"]) == (1, 1, 1)
    assert page["items"] == [other]
    assert client.get(CATEGORIES, headers=first, params={"page": 2, "page_size": 1}).json()["total"] == 2

    item = product(client, first, original["id"])
    assert client.delete(url, headers=first).status_code == 409
    assert client.post(f"{PRODUCTS}/{item['id']}/archive", headers=first).status_code == 409
    assert client.post(f"{PRODUCTS}/{item['id']}/archive", headers=first, json={"acknowledge_unknown_stock": True}).status_code == 200
    assert client.delete(url, headers=first).status_code == 409
    assert client.get(url, headers=first).status_code == 200
    deleted = client.delete(f"{CATEGORIES}/{other['id']}", headers=first)
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(f"{CATEGORIES}/{other['id']}", headers=first).status_code == 404


def test_cross_workspace_reads_writes_and_associations_look_missing(catalog_clients):
    client, auth, _ = catalog_clients
    first, second = auth(), auth()
    own_category = category(client, first)["id"]
    other_category = category(client, second)["id"]
    own_product = product(client, first, own_category)["id"]
    other_product = product(client, second, other_category)["id"]
    for method, template, foreign, data in [
        ("GET", CATEGORIES + "/{}", other_category, None),
        ("PATCH", CATEGORIES + "/{}", other_category, {"name": "Changed"}),
        ("DELETE", CATEGORIES + "/{}", other_category, None),
        ("GET", PRODUCTS + "/{}", other_product, None),
        ("PATCH", PRODUCTS + "/{}", other_product, {"name": "Changed"}),
        ("POST", PRODUCTS + "/{}/archive", other_product, None),
        ("POST", PRODUCTS + "/{}/restore", other_product, None),
    ]:
        foreign_response = client.request(method, template.format(foreign), headers=first, json=data)
        missing_response = client.request(method, template.format(uuid4()), headers=first, json=data)
        assert foreign_response.status_code == missing_response.status_code == 404
        assert foreign_response.json() == missing_response.json()
    invalid = client.post(PRODUCTS, headers=first, json=product_body(other_category, sku="OTHER"))
    assert invalid.status_code == 404
    assert client.patch(f"{PRODUCTS}/{own_product}", headers=first, json={"category_id": other_category}).status_code == 404
    assert client.get(PRODUCTS, params={"category_id": other_category}, headers=first).json()["total"] == 0
    assert client.get(CATEGORIES, headers=first).json()["total"] == 1
    assert client.get(PRODUCTS, headers=first).json()["total"] == 1


def test_products_keep_exact_cost_utc_and_balance_semantics(catalog_clients):
    client, auth, factory = catalog_clients
    headers = auth()
    group = category(client, headers)
    item = product(client, headers, group["id"], sku=" METRIC-1 ", unit_cost="12345678901234.5678", currency="USD")
    key = UUID(item["id"])
    path = f"{PRODUCTS}/{key}"
    assert item["sku"] == "METRIC-1"
    assert item["unit_cost"] == "12345678901234.5678"
    assert item["currency"] == "USD" and item["category_name"] == "Hardware"
    assert item["on_hand"] is None and item["reorder_threshold"] is None
    assert item["created_at"].endswith("Z") and item["updated_at"].endswith("Z")
    assert client.get(path, headers=headers).json() == item
    assert client.post(PRODUCTS, headers=headers, json=product_body(group["id"], sku="metric-1")).status_code == 409

    changed = client.patch(path, headers=headers, json={"unit_cost": "0.0017", "reorder_threshold": 0})
    assert changed.status_code == 200 and changed.json()["unit_cost"] == "0.0017"
    assert changed.json()["reorder_threshold"] == 0 and changed.json()["on_hand"] is None
    assert client.patch(path, headers=headers, json={"unit_cost": None}).status_code == 422
    assert client.patch(path, headers=headers, json={"unit_cost": None, "currency": None}).json()["unit_cost"] is None
    assert client.patch(path, headers=headers, json={"on_hand": 22}).status_code == 422
    with factory.begin() as session:
        workspace_id = session.get(Product, key).workspace_id
        assert session.get(InventoryBalance, (workspace_id, key)) is None
        session.add(InventoryBalance(workspace_id=workspace_id, product_id=key, on_hand=0))
        session.add(StockMovement(
            workspace_id=workspace_id, product_id=key, movement_type="received", quantity_delta=3,
            occurred_at=datetime.fromisoformat(item["created_at"]),
        ))
    assert client.get(path, headers=headers).json()["on_hand"] == 0
    assert client.patch(path, headers=headers, json={"base_unit": "box"}).status_code == 409
    assert client.post(f"{path}/archive", headers=headers).json()["is_active"] is False
    assert client.post(f"{path}/archive", headers=headers).status_code == 200
    assert client.get(PRODUCTS, headers=headers).json()["total"] == 0
    assert client.get(PRODUCTS, headers=headers, params={"status": "archived"}).json()["items"][0]["on_hand"] == 0
    assert client.get(path, headers=headers).json()["is_active"] is False
    assert client.post(PRODUCTS, headers=headers, json=product_body(group["id"], sku="metric-1")).status_code == 409
    assert client.post(f"{path}/restore", headers=headers).json()["is_active"] is True
    assert client.post(f"{path}/restore", headers=headers).status_code == 200
    assert client.delete(path, headers=headers).status_code == 422
    assert client.request("DELETE", path, headers=headers, json={"sku": "stale", "scope": "product_only"}).status_code == 409
    with factory() as session:
        assert session.get(InventoryBalance, (workspace_id, key)).on_hand == 0
        assert session.scalar(select(func.count()).select_from(StockMovement).where(StockMovement.product_id == key)) == 1


def test_product_search_sort_filter_and_stable_pages(catalog_clients):
    client, auth, _ = catalog_clients
    headers = auth()
    first = category(client, headers)["id"]
    second = category(client, headers, "Other")["id"]
    alpha = product(client, headers, first, name="Alpha", sku="LF_1")
    beta = product(client, headers, first, name="alpha", sku="LF-2")
    gamma = product(client, headers, second, name="Zeta", sku="ZX%3")
    for page_no, expected in enumerate(sorted([alpha["id"], beta["id"]]), start=1):
        page = client.get(PRODUCTS, headers=headers,
                          params={"category_id": first, "q": "AlPh", "page_size": 1, "page": page_no}).json()
        assert page["total"] == 2 and [row["id"] for row in page["items"]] == [expected]
    empty = client.get(PRODUCTS, headers=headers, params={"category_id": first, "page": 9}).json()
    assert empty["total"] == 2 and empty["items"] == []
    for term, item in [("_", alpha), ("%", gamma), ("lf-2", beta)]:
        result = client.get(PRODUCTS, headers=headers, params={"q": term}).json()
        assert result["total"] == 1 and result["items"] == [item]
    ordered = client.get(PRODUCTS, headers=headers, params={"sort_by": "sku", "sort_direction": "desc"}).json()
    assert ordered["items"][0] == gamma
    assert client.get(PRODUCTS, headers=headers, params={"sort_by": "created_at"}).json()["items"][0] == alpha
    client.post(f"{PRODUCTS}/{alpha['id']}/archive", headers=headers)
    assert client.get(PRODUCTS, headers=headers, params={"status": "all"}).json()["total"] == 3


def test_catalog_validation_and_no_mass_assignment(catalog_clients):
    client, auth, _ = catalog_clients
    headers = auth()
    group = category(client, headers)["id"]
    for body in [
        {}, {"name": " "}, {"name": "\x00"}, {"name": "a" * 121}, {"name": "a", "workspace_id": str(uuid4())},
        {"name": "a", "description": "\x00"},
    ]:
        response = client.post(CATEGORIES, headers=headers, json=body)
        assert response.status_code == 422 and response.json() == {"detail": "Invalid request."}

    for fields in [
        {"sku": ""}, {"base_unit": "\t"}, {"name": None}, {"category_id": "invalid"},
        {"unit_cost": "5"}, {"currency": "USD"}, {"unit_cost": 1.25, "currency": "USD"},
        {"unit_cost": "1.12345", "currency": "USD"}, {"unit_cost": "1e2", "currency": "USD"},
        {"unit_cost": "-1", "currency": "USD"}, {"unit_cost": "1", "currency": "usd"},
        {"reorder_threshold": -1}, {"reorder_threshold": 0.5}, {"reorder_threshold": True},
        {"reorder_threshold": 9007199254740992}, {"is_active": False}, {"on_hand": 20},
        {"workspace_id": str(uuid4())}, {"owner_subject": str(uuid4())},
    ]:
        response = client.post(PRODUCTS, headers=headers, json=product_body(group, **fields))
        assert response.status_code == 422 and response.json() == {"detail": "Invalid request."}
    item = product(client, headers, group)
    for fields in [{}, {"name": None}, {"category_id": None}, {"sku": None}, {"base_unit": None}, {"is_active": False}]:
        assert client.patch(f"{PRODUCTS}/{item['id']}", headers=headers, json=fields).status_code == 422
    assert client.patch(f"{CATEGORIES}/{group}", headers=headers, json={"name": None}).status_code == 422
    for params in [
        {"page": 0}, {"page_size": 101}, {"status": "deleted"}, {"sort_by": "unit_cost"},
        {"sort_direction": "desc; drop table"}, {"workspace_id": str(uuid4())}, {"q": "\x00"},
    ]:
        assert client.get(PRODUCTS, headers=headers, params=params).status_code == 422


def concurrent_inserts(engine, table, operation):
    gate = Barrier(2)

    def synchronize(_connection, _cursor, statement, _params, _context, _many):
        if statement.startswith(f"INSERT INTO {table} "):
            gate.wait(timeout=5)

    event.listen(engine, "before_cursor_execute", synchronize)
    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            return list(workers.map(operation, range(2)))
    finally:
        event.remove(engine, "before_cursor_execute", synchronize)


def test_concurrent_workspace_provisioning_returns_one_workspace(catalog_clients, catalog_database):
    client, auth, factory = catalog_clients
    headers = auth()
    replies = concurrent_inserts(catalog_database, "workspaces", lambda _: client.get(WORKSPACE, headers=headers))
    assert [reply.status_code for reply in replies] == [200, 200]
    assert replies[0].json() == replies[1].json()
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Workspace)) == 1


@pytest.mark.parametrize("table", ["categories", "products"])
def test_concurrent_normalized_uniqueness_is_a_conflict(catalog_clients, catalog_database, table):
    client, auth, _ = catalog_clients
    headers = auth()
    group = category(client, headers)["id"]
    url = f"{API}/{table}"
    bodies = [{"name": "Race"}, {"name": " race "}] if table == "categories" else [
        product_body(group, sku="RACE"), product_body(group, sku=" race "),
    ]
    replies = concurrent_inserts(catalog_database, table, lambda index: client.post(url, headers=headers, json=bodies[index]))
    assert sorted(reply.status_code for reply in replies) == [201, 409]
    assert client.get(url, headers=headers, params={"q": "race"}).json()["total"] == 1


def test_database_failure_rolls_back_and_response_does_not_expose_sql(catalog_clients):
    client, auth, factory = catalog_clients
    headers = auth()
    group = category(client, headers)["id"]

    def fail_on_commit(session):
        session.execute(text("SELECT private_failure_marker"))

    event.listen(factory, "before_commit", fail_on_commit)
    try:
        response = client.post(PRODUCTS, headers=headers, json=product_body(group))
    finally:
        event.remove(factory, "before_commit", fail_on_commit)
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error."}
    assert client.get(PRODUCTS, headers=headers).json()["total"] == 0
    assert product(client, headers, group)["sku"] == "P-001"
