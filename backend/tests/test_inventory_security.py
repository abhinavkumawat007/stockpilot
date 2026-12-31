from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, update
from sqlalchemy.exc import IntegrityError

from app.models import PurchaseOrder, PurchaseOrderItem, PurchaseReceipt, PurchaseReceiptItem, SupplierProduct
from app.schemas.movements import MAX_QUANTITY
from test_catalog_api import API, CATEGORIES, PRODUCTS, WORKSPACE, catalog_clients, catalog_database, category, product, product_body
from test_purchasing import ORDERS, SUPPLIERS, created, draft, receive, supplier
from test_stock_movements import HISTORY, opening


def assert_private(response, status):
    assert response.status_code == status
    assert "private" in response.headers["cache-control"]
    assert "no-store" in response.headers["cache-control"]


def test_all_inventory_resource_routes_enforce_workspace_and_private_responses(catalog_clients, signed):
    client, auth, _ = catalog_clients
    owner, outsider = auth(), auth()
    group = category(client, owner, "Private category")
    item = product(client, owner, group["id"], sku="PRIVATE-AUDIT", reorder_threshold=2)
    balance = created(opening(client, owner, item["id"], 0))
    vendor = supplier(client, owner, "Private supplier")
    terms = f"{SUPPLIERS}/{vendor['id']}/products/{item['id']}"
    assert_private(client.patch(terms, headers=owner, json={"lead_time_days": 2}), 200)
    order = created(client.post(ORDERS, headers=owner, json=draft(vendor["id"], item["id"])))
    order_path = f"{ORDERS}/{order['id']}"
    assert_private(client.post(order_path + "/submit", headers=owner), 200)
    assert_private(receive(client, owner, order, {order["items"][0]["id"]: 1}), 201)
    product_path = f"{PRODUCTS}/{item['id']}"
    category_path = f"{CATEGORIES}/{group['id']}"
    supplier_path = f"{SUPPLIERS}/{vendor['id']}"
    movement = {"idempotency_key": str(uuid4()), "movement_type": "received", "quantity_delta": 9}
    opening_body = {"idempotency_key": str(uuid4()), "quantity": 9, "reason": "Count checked"}
    receipt = {"idempotency_key": str(uuid4()), "items": [{"order_item_id": order["items"][0]["id"], "quantity": 1}]}

    resources = [
        ("GET", category_path, None), ("PATCH", category_path, {"name": "Changed"}), ("DELETE", category_path, None),
        ("DELETE", product_path, {"sku": item["sku"], "scope": "product_only"}),
        ("GET", product_path, None), ("PATCH", product_path, {"name": "Changed"}),
        ("POST", product_path + "/archive", None), ("POST", product_path + "/restore", None),
        ("GET", product_path + "/movements", None), ("POST", product_path + "/movements", movement),
        ("POST", product_path + "/opening-stock", opening_body), ("GET", f"{HISTORY}/{balance['id']}", None),
        ("GET", supplier_path, None), ("PATCH", supplier_path, {"name": "Changed"}),
        ("POST", supplier_path + "/archive", None), ("POST", supplier_path + "/restore", None),
        ("GET", supplier_path + "/products", None), ("PATCH", terms, {}), ("DELETE", terms, None),
        ("GET", order_path, None), ("PATCH", order_path, draft(vendor["id"], item["id"])),
        ("POST", order_path + "/submit", None), ("POST", order_path + "/cancel", None),
        ("GET", order_path + "/receipts", None), ("POST", order_path + "/receipts", receipt),
    ]
    lists = [CATEGORIES, PRODUCTS, HISTORY, SUPPLIERS, ORDERS]
    creates = [
        ("POST", CATEGORIES, {"name": "New category"}),
        ("POST", PRODUCTS, product_body(group["id"])),
        ("POST", SUPPLIERS, {"name": "New supplier"}),
        ("POST", ORDERS, draft(vendor["id"], item["id"])),
    ]
    routes = resources + creates + [("GET", path, None) for path in [WORKSPACE, *lists, API + "/dashboard/overview"]]
    # Check both missing credentials and expired signed credentials across every operation.
    expired = {"Authorization": "Bearer " + signed(exp=1).credentials}
    for method, path, payload in routes:
        for headers in ({}, expired):
            response = client.request(method, path, headers=headers, json=payload)
            assert_private(response, 401)
            assert response.headers["www-authenticate"] == "Bearer"
    for method, path, payload in resources:
        assert_private(client.request(method, path, headers=outsider, json=payload), 404)
    assert_private(client.post(PRODUCTS, headers=outsider, json=product_body(group["id"])), 404)
    assert_private(client.post(ORDERS, headers=outsider, json=draft(vendor["id"], item["id"])), 404)
    for path in lists:
        response = client.get(path, headers=outsider)
        assert_private(response, 200)
        assert response.json()["total"] == 0
    response = client.get(API + "/dashboard/overview", headers=outsider)
    assert_private(response, 200)
    assert response.json()["active_products"] == response.json()["open_orders"] == 0
    assert response.json()["recent_movements"] == []

    # A failed attempt must leave the owner's committed state unchanged.
    assert client.get(product_path, headers=owner).json()["on_hand"] == 1
    assert client.get(order_path, headers=owner).json()["status"] == "partially_received"
    assert client.get(order_path + "/receipts", headers=owner).json()["total"] == 1
    assert client.get(supplier_path + "/products", headers=owner).json()["total"] == 1


def test_search_literals_and_validation_errors_are_safe(catalog_clients):
    client, auth, _ = catalog_clients
    headers = auth()
    injection = "%_' OR 1=1 --"
    group = category(client, headers, injection)
    key = product(client, headers, group["id"], name=injection)["id"]
    vendor = supplier(client, headers, injection)
    category(client, headers, "Ordinary category")
    supplier(client, headers, "Ordinary supplier")
    assert opening(client, headers, key, 0).status_code == 201
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], key, reference=injection)))
    for path in [CATEGORIES, PRODUCTS, SUPPLIERS, ORDERS, HISTORY]:
        response = client.get(path, headers=headers, params={"q": injection})
        assert_private(response, 200)
        assert response.json()["total"] == 1
    for path in [PRODUCTS, SUPPLIERS]:
        response = client.get(path, headers=headers, params={"sort_by": injection})
        assert_private(response, 422)
        assert injection not in response.text
    assert_private(client.post(PRODUCTS, headers=headers, json=product_body(group["id"], on_hand=5)), 422)
    assert_private(client.post(PRODUCTS, headers=headers, json=product_body(group["id"])), 409)
    assert_private(client.post(f"{PRODUCTS}/{key}/movements", headers=headers,
                               json={"idempotency_key": str(uuid4()), "movement_type": "received", "quantity_delta": MAX_QUANTITY + 1}), 422)
    assert_private(client.post(ORDERS + f"/{order['id']}/receipts", headers=headers,
                               json={"idempotency_key": str(uuid4()), "items": [{"order_item_id": order['items'][0]['id'], "quantity": 1}]}), 409)


def test_unexpected_write_failure_is_redacted_and_rolls_back(catalog_clients):
    client, auth, factory = catalog_clients
    headers = auth()
    group = category(client, headers)["id"]

    def fail_on_commit(_session):
        raise RuntimeError("fixture private diagnostic")

    event.listen(factory, "before_commit", fail_on_commit)
    try:
        # TestClient raises an uncaught ASGI exception just as the HTTP server would
        # log an uncaught diagnostic. The request boundary must contain the error.
        response = client.post(PRODUCTS, headers=headers, json=product_body(group))
        assert_private(response, 500)
        assert response.json() == {"detail": "Internal server error."}
    finally:
        event.remove(factory, "before_commit", fail_on_commit)
    assert client.get(PRODUCTS, headers=headers).json()["total"] == 0


def test_purchasing_composite_foreign_keys_reject_mismatched_references(catalog_clients):
    client, auth, factory = catalog_clients
    actors = [uuid4(), uuid4()]
    records = []
    for actor in actors:
        headers = auth(actor)
        vendor = supplier(client, headers)
        item = product(client, headers, category(client, headers)["id"])
        movement = created(opening(client, headers, item["id"], 0))
        assert client.patch(f"{SUPPLIERS}/{vendor['id']}/products/{item['id']}", headers=headers, json={}).status_code == 200
        order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], item["id"])))
        assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
        receipt = created(receive(client, headers, order, {order["items"][0]["id"]: 1}))
        records.append({name: UUID(identifier) for name, identifier in {
            "supplier": vendor["id"], "product": item["id"], "order": order["id"],
            "line": order["items"][0]["id"], "receipt": receipt["id"], "opening": movement["id"],
        }.items()})
    own, foreign = records
    unreceived = created(client.post(ORDERS, headers=auth(actors[0]),
                                     json=draft(str(own["supplier"]), str(own["product"]), reference="Unreceived draft")))
    statements = [
        (update(SupplierProduct).where(SupplierProduct.supplier_id == own["supplier"])
         .values(product_id=foreign["product"]), "fk_supplier_products_product"),
        (update(PurchaseOrder).where(PurchaseOrder.id == own["order"])
         .values(supplier_id=foreign["supplier"]), "fk_purchase_orders_supplier"),
        (update(PurchaseOrder).where(PurchaseOrder.id == own["order"])
         .values(actor_subject=actors[1]), "fk_purchase_orders_actor"),
        (update(PurchaseOrderItem).where(PurchaseOrderItem.id == UUID(unreceived["items"][0]["id"]))
         .values(product_id=foreign["product"]), "fk_purchase_order_items_product"),
        (update(PurchaseReceipt).where(PurchaseReceipt.id == own["receipt"])
         .values(actor_subject=actors[1]), "fk_purchase_receipts_actor"),
        (update(PurchaseReceiptItem).where(PurchaseReceiptItem.receipt_id == own["receipt"])
         .values(order_item_id=foreign["line"]), "fk_purchase_receipt_items_order_item"),
        (update(PurchaseReceiptItem).where(PurchaseReceiptItem.receipt_id == own["receipt"])
         .values(receipt_id=foreign["receipt"]), "fk_purchase_receipt_items_receipt"),
        (update(PurchaseReceiptItem).where(PurchaseReceiptItem.receipt_id == own["receipt"])
         .values(movement_id=foreign["opening"]), "fk_purchase_receipt_items_movement"),
    ]
    with factory() as session:
        for statement, constraint in statements:
            with pytest.raises(IntegrityError) as caught, session.begin_nested():
                session.execute(statement)
            assert caught.value.orig.diag.constraint_name == constraint
