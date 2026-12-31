from decimal import Decimal, localcontext
from uuid import UUID, uuid4

from sqlalchemy import event, func, select, update

from app.models import Product, PurchaseReceipt, PurchaseReceiptItem, StockMovement
from app.schemas.movements import MAX_QUANTITY
from test_catalog_api import API, PRODUCTS, catalog_clients, catalog_database, category, product
from test_stock_movements import assert_ledger, opening, race

SUPPLIERS = f"{API}/suppliers"
ORDERS = f"{API}/purchase-orders"


def created(response):
    assert response.status_code == 201, response.text
    return response.json()


def supplier(client, headers, name="Tool vendor"):
    return created(client.post(SUPPLIERS, headers=headers, json={"name": name}))


def draft(supplier_id, *products, reference="PO-01", quantity=10, cost="0.1234", **changes):
    return {
        "supplier_id": supplier_id, "reference": reference, "currency": "USD",
        "order_date": "2025-12-01", "expected_delivery_date": "2025-12-08",
        "items": [{"product_id": key, "ordered_quantity": quantity, "unit_cost": cost} for key in products],
        **changes,
    }


def receive(client, headers, order, amounts, key=None, **changes):
    return client.post(f"{ORDERS}/{order['id']}/receipts", headers=headers, json={
        "idempotency_key": str(key or uuid4()),
        "items": [{"order_item_id": item_id, "quantity": quantity} for item_id, quantity in amounts.items()],
        **changes,
    })


def test_order_detail_during_concurrent_receipt_is_consistent(catalog_clients, catalog_database):
    client, auth, _ = catalog_clients
    headers = auth()
    key = product(client, headers, category(client, headers)["id"])["id"]
    assert opening(client, headers, key, 0).status_code == 201
    vendor = supplier(client, headers)
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, quantity=2)))
    path = f"{ORDERS}/{order['id']}"
    assert client.post(path + "/submit", headers=headers).status_code == 200
    line_id = order["items"][0]["id"]
    committed = False

    def after_order_read(_conn, _cursor, statement, _params, _context, _many):
        nonlocal committed
        if not committed and "FROM purchase_orders JOIN suppliers" in statement:
            committed = True
            # Commit a delivery immediately after the detail query's database snapshot.
            # The reader has already executed its first SELECT at this point.
            assert receive(client, headers, order, {line_id: 2}).status_code == 201

    event.listen(catalog_database, "after_cursor_execute", after_order_read)
    try:
        response = client.get(path, headers=headers)
        assert response.status_code == 200
    finally:
        event.remove(catalog_database, "after_cursor_execute", after_order_read)
    assert committed
    snapshot = response.json()
    assert (snapshot["status"], snapshot["items"][0]["received_quantity"]) == ("ordered", 0)
    assert client.get(path, headers=headers).json()["status"] == "received"


def test_suppliers_and_terms_lifecycle_and_isolation(catalog_clients):
    client, auth, _ = catalog_clients
    owner, outsider = auth(), auth()
    vendor = supplier(client, owner)
    alternative = supplier(client, owner, "Second source")
    key = product(client, owner, category(client, owner)["id"])["id"]
    foreign_key = product(client, outsider, category(client, outsider)["id"])["id"]
    path = f"{SUPPLIERS}/{vendor['id']}"
    assert client.post(SUPPLIERS, headers=owner, json={"name": "TOOL VENDOR"}).status_code == 409
    assert client.patch(path, headers=owner, json={"contact_name": "Sales team", "email": "sales@example.test"}).status_code == 200
    assert client.get(SUPPLIERS, headers=owner, params={"q": "sales", "page_size": 1, "sort_by": "name"}).json()["total"] == 1
    assert client.get(path, headers=outsider).status_code == 404
    assert client.patch(f"{path}/products/{foreign_key}", headers=owner, json={}).status_code == 404

    terms_path = f"{path}/products/{key}"
    terms = client.patch(terms_path, headers=owner, json={"supplier_reference": "AB", "lead_time_days": None,
                                                        "minimum_order_quantity": 7, "unit_cost": "0.0012", "currency": "USD"})
    assert terms.status_code == 200
    assert terms.json()["lead_time_days"] is None and terms.json()["unit_cost"] == "0.0012"
    assert client.patch(f"{SUPPLIERS}/{alternative['id']}/products/{key}", headers=owner,
                        json={"lead_time_days": 12, "unit_cost": "1.0312", "currency": "EUR"}).status_code == 200
    assert client.patch(terms_path, headers=owner, json={"unit_cost": "1.0000"}).status_code == 422
    assert client.patch(terms_path, headers=owner, json={"lead_time_days": -1}).status_code == 422
    assert client.patch(terms_path, headers=outsider, json={}).status_code == 404
    assert client.get(f"{path}/products", headers=owner, params={"q": "AB"}).json()["total"] == 1
    assert client.post(f"{path}/archive", headers=owner).json()["is_active"] is False
    assert client.get(SUPPLIERS, headers=owner, params={"status": "archived"}).json()["total"] == 1
    assert client.patch(terms_path, headers=owner, json={}).status_code == 409
    assert client.post(f"{path}/restore", headers=owner).json()["is_active"] is True
    assert client.delete(terms_path, headers=owner).status_code == 204
    assert client.get(f"{path}/products", headers=owner).json()["total"] == 0


def test_draft_validation_exact_totals_minimums_and_closed_transitions(catalog_clients):
    client, auth, sessions = catalog_clients
    headers = auth()
    vendor = supplier(client, headers)
    key = product(client, headers, category(client, headers)["id"])["id"]
    supplier_terms = f"{SUPPLIERS}/{vendor['id']}/products/{key}"
    assert client.patch(supplier_terms, headers=headers, json={"minimum_order_quantity": 4, "unit_cost": "1.2000", "currency": "USD"}).status_code == 200
    for bad in (0, -1, 2.5, MAX_QUANTITY + 1):
        assert client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, quantity=bad)).status_code == 422
    assert client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, key)).status_code == 422
    assert client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, cost="0.12345")).status_code == 422
    assert client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, expected_delivery_date="2025-11-30")).status_code == 422
    assert client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, actor_subject=str(uuid4()))).status_code == 422

    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, quantity=3)))
    path = f"{ORDERS}/{order['id']}"
    assert order["total_cost"] == "0.3702"
    assert client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, reference="po-01")).status_code == 409
    assert client.post(f"{path}/submit", headers=headers).status_code == 409
    assert receive(client, headers, order, {order["items"][0]["id"]: 1}).status_code == 409
    assert client.patch(f"{PRODUCTS}/{key}", headers=headers, json={"base_unit": "box"}).status_code == 409
    revised = client.patch(path, headers=headers, json=draft(vendor["id"], key, quantity=MAX_QUANTITY, cost="99999999999999.9999"))
    assert revised.status_code == 200, revised.text
    with localcontext() as context:
        context.prec = 50
        expected = format(MAX_QUANTITY * Decimal("99999999999999.9999"), "f")
    assert revised.json()["total_cost"] == expected
    assert client.patch(supplier_terms, headers=headers, json={"unit_cost": "20.0000", "currency": "EUR"}).status_code == 200
    assert client.post(f"{path}/submit", headers=headers).json()["status"] == "ordered"
    assert client.patch(path, headers=headers, json=draft(vendor["id"], key)).status_code == 409
    assert client.post(f"{path}/submit", headers=headers).status_code == 409
    assert client.get(ORDERS, headers=headers, params={"status": "ordered", "q": "PO-01"}).json()["items"][0]["total_cost"] == expected
    assert_ledger(sessions, key, None, 0)


def test_receipt_partial_and_complete_qty_and_ledger(catalog_clients):
    client, auth, sessions = catalog_clients
    headers = auth()
    other = auth()
    vendor = supplier(client, headers)
    key = product(client, headers, category(client, headers)["id"])["id"]
    assert opening(client, headers, key, 0).status_code == 201
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key)))
    path = f"{ORDERS}/{order['id']}"
    line_id = order["items"][0]["id"]
    assert client.get(path, headers=other).status_code == 404
    assert client.get(f"{path}/receipts", headers=other).status_code == 404
    assert receive(client, other, order, {line_id: 2}).status_code == 404
    assert client.post(f"{path}/submit", headers=headers).status_code == 200

    key_for_delivery = uuid4()
    partial = created(receive(client, headers, order, {line_id: 4}, key_for_delivery, reference="PACK-1"))
    assert partial["order_status_after"] == "partially_received"
    assert client.get(path, headers=headers).json()["items"][0]["outstanding_quantity"] == 6
    assert receive(client, headers, order, {line_id: 7}).status_code == 409
    second = created(receive(client, headers, order, {line_id: 6}, reference="PACK-2"))
    assert second["order_status_after"] == "received"
    assert created(receive(client, headers, order, {line_id: 4}, key_for_delivery, reference="PACK-1")) == partial
    assert receive(client, headers, order, {line_id: 5}, key_for_delivery).status_code == 409
    assert client.post(f"{path}/cancel", headers=headers).status_code == 409
    assert client.get(f"{path}/receipts", headers=headers, params={"page_size": 1}).json()["total"] == 2
    movement = client.get(f"{API}/movements/{partial['items'][0]['movement_id']}", headers=headers).json()
    assert (movement["quantity_delta"], movement["transaction_reference"], movement["on_hand_after"]) == (4, "PACK-1", 4)
    assert_ledger(sessions, key, 10, 3)


def test_two_item_receipt_is_atomic_when_second_balance_is_unknown(catalog_clients):
    client, auth, sessions = catalog_clients
    headers = auth()
    vendor = supplier(client, headers)
    group = category(client, headers)["id"]
    keys = sorted([product(client, headers, group, sku="ONE")["id"], product(client, headers, group, sku="TWO")["id"]])
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], *keys)))
    path = f"{ORDERS}/{order['id']}"
    assert client.post(f"{path}/submit", headers=headers).status_code == 200
    assert opening(client, headers, keys[0], 2).status_code == 201
    quantities = {line["id"]: 5 for line in order["items"]}
    retry_key = uuid4()
    rejected = receive(client, headers, order, quantities, retry_key)
    assert rejected.status_code == 409 and "Initialize stock" in rejected.json()["detail"]
    assert client.get(f"{path}/receipts", headers=headers).json()["total"] == 0
    assert all(line["received_quantity"] == 0 for line in client.get(path, headers=headers).json()["items"])
    assert_ledger(sessions, keys[0], 2, 1)
    assert_ledger(sessions, keys[1], None, 0)
    assert opening(client, headers, keys[1], 0).status_code == 201
    assert len(created(receive(client, headers, order, quantities, retry_key))["items"]) == 2
    assert_ledger(sessions, keys[0], 7, 2)
    assert_ledger(sessions, keys[1], 5, 2)


def test_concurrent_purchase_receipts_serialize_and_deduplicate(catalog_clients):
    client, auth, sessions = catalog_clients
    headers = auth()
    vendor = supplier(client, headers)
    key = product(client, headers, category(client, headers)["id"])["id"]
    assert opening(client, headers, key, 0).status_code == 201
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key)))
    identifier = order["items"][0]["id"]
    path = f"{ORDERS}/{order['id']}"
    assert client.post(f"{path}/submit", headers=headers).status_code == 200
    idem = uuid4()
    a, b = race(lambda: receive(client, headers, order, {identifier: 3}, idem),
                lambda: receive(client, headers, order, {identifier: 3}, idem))
    assert created(a) == created(b)
    c, d = race(lambda: receive(client, headers, order, {identifier: 5}),
                lambda: receive(client, headers, order, {identifier: 5}))
    assert sorted((c.status_code, d.status_code)) == [201, 409]
    assert_ledger(sessions, key, 8, 3)
    with sessions() as db:
        receipt_count = db.scalar(select(func.count()).select_from(PurchaseReceipt))
        quantity = db.scalar(select(func.sum(PurchaseReceiptItem.quantity)).join(
            StockMovement, PurchaseReceiptItem.movement_id == StockMovement.id
        ).where(PurchaseReceiptItem.quantity == StockMovement.quantity_delta, StockMovement.product_id == UUID(key)))
        assert (receipt_count, quantity) == (2, 8)


def test_cancel_partial_preserves_received_and_archived_policy(catalog_clients):
    client, auth, sessions = catalog_clients
    headers = auth()
    vendor = supplier(client, headers)
    key = product(client, headers, category(client, headers)["id"])["id"]
    assert opening(client, headers, key, 1).status_code == 201
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key)))
    path = f"{ORDERS}/{order['id']}"
    line = order["items"][0]["id"]
    assert client.post(f"{path}/submit", headers=headers).status_code == 200
    assert client.post(f"{SUPPLIERS}/{vendor['id']}/archive", headers=headers).status_code == 200
    assert client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, reference="BLOCKED")).status_code == 409
    # Archiving while an open PO or positive stock exists is rejected.
    assert client.post(f"{PRODUCTS}/{key}/archive", headers=headers).status_code == 409
    with sessions.begin() as db:
        db.execute(update(Product).where(Product.id == UUID(key)).values(is_active=False))
    assert receive(client, headers, order, {line: 2}).status_code == 409
    assert client.post(f"{PRODUCTS}/{key}/restore", headers=headers).status_code == 200
    created(receive(client, headers, order, {line: 2}))
    cancelled = client.post(f"{path}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    item = cancelled.json()["items"][0]
    assert (item["ordered_quantity"], item["received_quantity"], item["cancelled_quantity"], item["outstanding_quantity"]) == (10, 2, 8, 0)
    assert receive(client, headers, order, {line: 1}).status_code == 409
    assert_ledger(sessions, key, 3, 2)


def test_distinct_orders_and_an_ordinary_movement_share_product_locks(catalog_clients):
    client, auth, sessions = catalog_clients
    headers = auth()
    vendor = supplier(client, headers)
    group = category(client, headers)["id"]
    one = product(client, headers, group, sku="A-SHARED")["id"]
    two = product(client, headers, group, sku="Z-SHARED")["id"]
    assert opening(client, headers, one, 0).status_code == 201
    assert opening(client, headers, two, 0).status_code == 201
    first = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], one, two, quantity=2)))
    second = created(client.post(ORDERS, headers=headers,
                                 json=draft(vendor["id"], two, one, reference="PO-02", quantity=3)))
    for order in (first, second):
        assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
    first_lines = {item["id"]: 2 for item in first["items"]}
    reversed_lines = {item["id"]: 3 for item in reversed(second["items"])}
    outcomes = race(
        lambda: receive(client, headers, first, first_lines),
        lambda: receive(client, headers, second, reversed_lines),
        lambda: client.post(f"{PRODUCTS}/{one}/movements", headers=headers, json={
            "movement_type": "received", "quantity_delta": 4, "idempotency_key": str(uuid4()),
        }),
    )
    assert all(response.status_code == 201 for response in outcomes)
    assert_ledger(sessions, one, 9, 4)
    assert_ledger(sessions, two, 5, 3)
