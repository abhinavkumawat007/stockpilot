"""Planning evidence against synthetic owner-scoped PostgreSQL records."""
from datetime import UTC, datetime, timedelta
from statistics import median
from time import perf_counter
from uuid import uuid4

from sqlalchemy import event

from test_catalog_api import API, catalog_clients, catalog_database, category, product
from test_forecast_readiness import insert_days, owned_product
from test_purchasing import ORDERS, SUPPLIERS, created, draft, receive, supplier
from test_stock_movements import opening


URL = API + "/replenishment/readiness"


def read(client, headers, key):
    response = client.get(URL, headers=headers, params={"product_id": str(key)})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def test_owner_and_query_boundary(owned_product, signed):
    client, auth, _, headers, _, key, _ = owned_product
    params = {"product_id": str(key)}
    for identity, query, expected in [
        ({}, params, 401),
        ({"Authorization": "Bearer " + signed(wrong_key=True).credentials}, params, 401),
        (auth(), params, 404), (headers, {"product_id": str(uuid4())}, 404),
        (headers, {}, 422), (headers, {"product_id": "bad"}, 422),
        (headers, {"product_id": [str(key), str(key)]}, 422),
        (headers, params | {"workspace_id": str(uuid4())}, 422),
        (headers, params | {"strategy": "lightgbm"}, 422),
    ]:
        response = client.get(URL, headers=identity, params=query)
        assert response.status_code == expected and response.headers["cache-control"] == "private, no-store"
        assert "on_hand" not in response.text


def test_no_balance_zero_and_unconfigured_policy(catalog_clients):
    client, auth, _ = catalog_clients
    headers = auth()
    key = product(client, headers, category(client, headers)["id"], base_unit="Box of 12", reorder_threshold=8)["id"]
    data = read(client, headers, key)
    assert data["base_unit"] == "Box of 12" and data["on_hand"] is None
    assert data["inbound"]["confirmed_units"] == "0"
    assert data["forecast_readiness"]["missing_days"] == 28
    assert data["reason_codes"] == ["unknown_stock", "insufficient_sales_history", "supplier_missing",
                                    "reservations_untracked", "policy_incomplete"]
    created(opening(client, headers, key, 0))
    zero = read(client, headers, key)
    assert zero["on_hand"] == 0 and "unknown_stock" not in zero["reason_codes"]
    assert zero["inventory_position"] is zero["available_to_promise"] is zero["reserved_units"] is None


def test_candidates_and_ma28_are_separate_from_policy(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    today = datetime.now(UTC).date()
    insert_days(factory, workspace, key, subject, [today - timedelta(days=i) for i in range(1, 28)], verified_at=datetime.now(UTC))
    created(opening(client, headers, str(key), 11))
    first = supplier(client, headers)["id"]
    url = f"{SUPPLIERS}/{first}/products/{key}"
    assert client.patch(url, headers=headers, json={"minimum_order_quantity": 4}).status_code == 200
    data = read(client, headers, key)
    assert data["forecast_readiness"]["verified_days"] == 27
    assert "lead_time_missing" in data["reason_codes"] and data["suppliers"][0]["lead_time_days"] is None
    insert_days(factory, workspace, key, subject, [today - timedelta(days=28)], verified_at=datetime.now(UTC))
    assert client.patch(url, headers=headers, json={"lead_time_days": 0, "minimum_order_quantity": 4}).status_code == 200
    data = read(client, headers, key)
    assert data["forecast_readiness"]["status"] == "ready" and data["status"] == "blocked"
    assert data["on_hand"] == 11 and data["suppliers"][0]["minimum_order_quantity"] == 4
    assert data["reason_codes"] == ["reservations_untracked", "policy_incomplete"]
    second = supplier(client, headers, "Alternative")["id"]
    assert client.patch(f"{SUPPLIERS}/{second}/products/{key}", headers=headers,
                        json={"lead_time_days": 15}).status_code == 200
    multiple = read(client, headers, key)
    assert "supplier_choice_required" in multiple["reason_codes"] and multiple["preferred_supplier_id"] is None
    assert {s["lead_time_days"] for s in multiple["suppliers"]} == {0, 15}
    assert multiple == read(client, headers, key)
    for vendor in (first, second):
        assert client.post(f"{SUPPLIERS}/{vendor}/archive", headers=headers).status_code == 200
    assert "supplier_inactive" in read(client, headers, key)["reason_codes"]


def test_inbound_and_concurrent_receipt(owned_product, catalog_database):
    client, _, _, headers, _, key, _ = owned_product
    created(opening(client, headers, str(key), 2))
    vendor = supplier(client, headers)
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], str(key), expected_delivery_date=None)))
    path = f"{ORDERS}/{order['id']}"
    line = order["items"][0]["id"]
    assert read(client, headers, key)["inbound"]["confirmed_units"] == "0"
    assert client.post(path + "/submit", headers=headers).status_code == 200
    idem = uuid4()
    delivered = []

    def concurrent(_conn, _cursor, sql, *_):
        if not delivered and "inventory_balances" in sql:
            delivered.append(True)
            created(receive(client, headers, order, {line: 3}, idem))

    event.listen(catalog_database, "after_cursor_execute", concurrent)
    try:
        before = read(client, headers, key)
    finally:
        event.remove(catalog_database, "after_cursor_execute", concurrent)
    assert delivered and before["on_hand"] == 2 and before["inbound"]["confirmed_units"] == "10"
    assert "delivery_date_missing" in before["reason_codes"]
    created(receive(client, headers, order, {line: 3}, idem))
    partial = read(client, headers, key)
    assert partial["on_hand"] == 5 and partial["inbound"]["confirmed_units"] == "7"
    created(receive(client, headers, order, {line: 2}))
    assert read(client, headers, key)["inbound"]["confirmed_units"] == "5"
    assert client.post(path + "/cancel", headers=headers).status_code == 200
    cancelled = read(client, headers, key)
    assert cancelled["on_hand"] == 7 and cancelled["inbound"]["confirmed_units"] == "0"
    other = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], str(key), reference="second")))
    assert client.post(f"{ORDERS}/{other['id']}/submit", headers=headers).status_code == 200
    assert "delivery_overdue" in read(client, headers, key)["reason_codes"]
    created(receive(client, headers, other, {other["items"][0]["id"]: 10}))
    final = read(client, headers, key)
    assert final["on_hand"] == 17 and final["inbound"]["confirmed_units"] == "0"


def test_read_only_bounded_queries_and_timing(owned_product, catalog_database):
    client, _, factory, headers, workspace, key, subject = owned_product
    today = datetime.now(UTC).date()
    insert_days(factory, workspace, key, subject, [today - timedelta(days=i) for i in range(1, 29)], verified_at=datetime.now(UTC))
    created(opening(client, headers, str(key), 3))
    vendor = supplier(client, headers)["id"]
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor, str(key))))
    assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
    calls, times = [], []

    def trace(_conn, _cursor, sql, *_):
        calls.append(sql.split()[0])
        assert sql.startswith(("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY", "SELECT", "WITH"))

    event.listen(catalog_database, "before_cursor_execute", trace)
    try:
        for _ in range(20):
            start = perf_counter()
            result = read(client, headers, key)
            times.append((perf_counter() - start) * 1000)
            assert result["inbound"]["confirmed_units"] == "10"
    finally:
        event.remove(catalog_database, "before_cursor_execute", trace)
    assert calls == ["SET", "SELECT", "WITH", "WITH", "SELECT", "SELECT"] * 20
    print(f"Planning n=20 median TestClient {median(times):.3f}ms")


def test_inconsistent_line_and_receipt_evidence_fails_closed(owned_product):
    from sqlalchemy import update
    from app.models import PurchaseOrderItem

    client, _, factory, headers, _, key, _ = owned_product
    vendor = supplier(client, headers)
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], str(key))))
    assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
    # Simulate legacy inconsistencies in this disposable schema only.
    with factory.begin() as db:
        db.execute(update(PurchaseOrderItem).where(PurchaseOrderItem.product_id == key)
                   .values(base_unit="case", received_quantity=1))
    data = read(client, headers, key)
    assert data["inbound"]["confirmed_units"] is None
    assert set(data["inbound"]["issues"]) == {"unit_mismatch", "receipt_mismatch", "invalid_order_state"}
    assert {"unsupported_unit", "unavailable_supply_data"} <= set(data["reason_codes"])
