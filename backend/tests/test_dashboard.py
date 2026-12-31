from uuid import UUID

from sqlalchemy import event, text

from app.schemas.movements import MAX_QUANTITY
from app.services.dashboard import OVERVIEW_SQL
from test_catalog_api import API, PRODUCTS, catalog_clients, catalog_database, category, product
from test_purchasing import ORDERS, created, draft, receive, supplier
from test_stock_movements import move, opening, race

DASHBOARD = f"{API}/dashboard/overview"


def overview(client, headers):
    response = client.get(DASHBOARD, headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    data = response.json()
    assert data["snapshot_at"].endswith("Z")
    assert data["historical_comparisons_available"] is False
    assert data["active_products"] == sum(data["health"].values())
    assert data["known_balances"] + data["missing_balances"] == data["active_products"]
    assert data["low_stock"] == data["health"]["low"]
    return data


def test_empty_overview_and_workspace_scope(catalog_clients):
    client, auth, _ = catalog_clients
    assert client.get(DASHBOARD).status_code == 401
    headers, foreign = auth(), auth()
    empty = overview(client, headers)
    assert empty["active_products"] == empty["open_orders"] == 0
    assert empty["stock_by_unit"] == empty["recent_movements"] == []
    assert empty["health"] == {"healthy": 0, "low": 0, "out": 0, "unknown": 0}
    assert set(empty["availability"].values()) == {"ready"}
    key = product(client, foreign, category(client, foreign)["id"])["id"]
    assert opening(client, foreign, key, 22).status_code == 201
    assert overview(client, foreign)["known_balances"] == 1
    assert overview(client, headers)["active_products"] == 0
    # A supplied workspace parameter cannot choose another tenant.
    response = client.get(DASHBOARD, headers=headers, params={"workspace_id": overview(client, foreign)["workspace"]["id"]})
    assert response.status_code == 200 and response.json()["workspace"]["id"] == empty["workspace"]["id"]


def test_unknown_zero_boundaries_and_exact_unit_totals(catalog_clients):
    client, auth, _ = catalog_clients
    headers = auth()
    group = category(client, headers)["id"]
    missing = product(client, headers, group, sku="UNKNOWN", reorder_threshold=4)["id"]
    initial = overview(client, headers)
    assert initial["availability"]["stock"] == initial["availability"]["low_stock"] == "unavailable"
    assert initial["stock_by_unit"][0]["on_hand"] is None
    cases = [
        ("ZERO", 0, None, "each"),
        ("LOW", 4, 4, "each"),
        ("HEALTHY", 5, 4, "each"),
        ("NO-THRESHOLD", 7, None, "kg"),
        ("HUGE-ONE", MAX_QUANTITY, 1, "kg"),
        ("HUGE-TWO", MAX_QUANTITY, 1, "kg"),
        ("ARCHIVED", 20, 20, "each"),
    ]
    for sku, quantity, threshold, unit in cases:
        key = product(client, headers, group, sku=sku, base_unit=unit, reorder_threshold=threshold)["id"]
        assert opening(client, headers, key, quantity).status_code == 201
        if sku == "ARCHIVED":
            assert move(client, headers, key, "adjusted", -quantity, reason="Reconciled before archive").status_code == 201
            assert client.post(f"{PRODUCTS}/{key}/archive", headers=headers).status_code == 200
    data = overview(client, headers)
    assert data["active_products"] == 7
    assert data["health"] == {"healthy": 3, "low": 1, "out": 1, "unknown": 2}
    assert data["known_balances"] == 6 and data["missing_balances"] == 1
    assert data["availability"]["stock"] == data["availability"]["low_stock"] == "partial"
    assert data["stock_by_unit"] == [
        {"base_unit": "each", "products": 4, "known_products": 3, "on_hand": "9"},
        {"base_unit": "kg", "products": 3, "known_products": 3, "on_hand": str(2 * MAX_QUANTITY + 7)},
    ]
    assert opening(client, headers, missing, 0).status_code == 201
    data = overview(client, headers)
    assert data["availability"]["stock"] == "ready"
    assert data["health"]["out"] == 2


def test_open_order_transitions_and_receipt_references(catalog_clients):
    client, auth, _ = catalog_clients
    headers = auth()
    key = product(client, headers, category(client, headers)["id"], reorder_threshold=2)["id"]
    vendor = supplier(client, headers)
    assert opening(client, headers, key, 0).status_code == 201
    first = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, reference="PO-LIVE")))
    path = f"{ORDERS}/{first['id']}"
    line = first["items"][0]["id"]
    assert overview(client, headers)["open_orders"] == 0
    assert client.post(f"{path}/submit", headers=headers).status_code == 200
    data = overview(client, headers)
    assert data["open_orders"] == 1 and data["stock_by_unit"][0]["on_hand"] == "0"
    receipt = created(receive(client, headers, first, {line: 4}, reference="PACK-LIVE"))
    data = overview(client, headers)
    assert data["open_orders"] == 1 and data["stock_by_unit"][0]["on_hand"] == "4"
    item = data["recent_movements"][0]
    assert item["purchase_receipt_id"] == receipt["id"] and item["purchase_order_reference"] == "PO-LIVE"
    assert item["purchase_receipt_reference"] == item["transaction_reference"] == "PACK-LIVE"
    assert "actor_subject" not in item
    assert client.post(f"{path}/cancel", headers=headers).status_code == 200
    data = overview(client, headers)
    assert data["open_orders"] == 0 and data["stock_by_unit"][0]["on_hand"] == "4"
    second = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, reference="COMPLETE", quantity=3)))
    assert client.post(f"{ORDERS}/{second['id']}/submit", headers=headers).status_code == 200
    created(receive(client, headers, second, {second["items"][0]["id"]: 3}))
    assert overview(client, headers)["open_orders"] == 0


def test_bounded_history_keeps_archived_products_and_stable_order(catalog_clients):
    client, auth, _ = catalog_clients
    headers = auth()
    key = product(client, headers, category(client, headers)["id"], sku="HISTORY")["id"]
    first = created(opening(client, headers, key, 0))
    posted = [first]
    for _ in range(7):
        posted.append(created(move(client, headers, key, "received", 1, occurred_at="2025-12-01T12:00:00Z")))
    posted.append(created(move(client, headers, key, "adjusted", -7,
                               reason="Reconciled before archive", occurred_at="2025-12-01T12:00:00Z")))
    assert client.post(f"{PRODUCTS}/{key}/archive", headers=headers).status_code == 200
    data = overview(client, headers)
    assert data["active_products"] == 0
    expected = sorted(posted, key=lambda row: (row["occurred_at"], row["id"]), reverse=True)[:5]
    # Opening is the latest event. The other events deliberately tie on occurrence time.
    assert [row["id"] for row in data["recent_movements"]] == [row["id"] for row in expected]
    assert all(row["sku"] == "HISTORY" for row in data["recent_movements"])


def test_overview_snapshot_during_concurrent_receipt_and_movement(catalog_clients, catalog_database):
    client, auth, _ = catalog_clients
    headers = auth()
    key = product(client, headers, category(client, headers)["id"], reorder_threshold=4)["id"]
    vendor = supplier(client, headers)
    opening(client, headers, key, 5)
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, quantity=4)))
    assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200

    def read():
        return [overview(client, headers) for _ in range(4)]

    # Confirm the business read is a single statement even when multiple items have posted.
    statements = []

    def count_statement(_conn, _cursor, statement, _params, _context, _many):
        if "WITH active_stock AS" in statement:
            statements.append(statement)

    event.listen(catalog_database, "before_cursor_execute", count_statement)
    try:
        receipt, shipment, reads = race(
            lambda: receive(client, headers, order, {order["items"][0]["id"]: 4}),
            lambda: move(client, headers, key, "shipped", -1),
            read,
        )
        assert receipt.status_code == shipment.status_code == 201
        reads.append(overview(client, headers))
        assert len(statements) == len(reads)
    finally:
        event.remove(catalog_database, "before_cursor_execute", count_statement)

    for data in reads:
        rows = data["recent_movements"]
        on_hand = int(data["stock_by_unit"][0]["on_hand"])
        assert on_hand == sum(row["quantity_delta"] for row in rows)
        assert data["open_orders"] == (0 if any(row["purchase_receipt_id"] for row in rows) else 1)
        assert data["low_stock"] == int(0 < on_hand <= 4)
    assert reads[-1]["stock_by_unit"][0]["on_hand"] == "8"


def test_query_plan_executes_with_existing_indexes(catalog_clients, catalog_database):
    client, auth, _ = catalog_clients
    headers = auth()
    workspace = overview(client, headers)["workspace"]["id"]
    with catalog_database.connect() as connection:
        plan = connection.execute(text("EXPLAIN (FORMAT JSON) " + OVERVIEW_SQL.text), {"workspace_id": UUID(workspace)}).scalar_one()
    assert plan[0]["Plan"]["Node Type"]
