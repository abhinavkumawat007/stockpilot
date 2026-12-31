from uuid import uuid4

import pytest
from sqlalchemy import func, select, text, update

from app.models import (DailySalesObservation, InventoryBalance, Product, PurchaseOrderItem,
                        ReplenishmentPolicy, StockMovement, SupplierProduct)
from app.models.inventory import ProductDeletion

from test_catalog_api import API, PRODUCTS, product, catalog_clients, catalog_database
from test_forecast_readiness import owned_product
from test_planning_policy import call, setup_terms
from test_purchasing import ORDERS, SUPPLIERS, created, draft, receive, supplier
from test_sales_ingestion import SALES, values
from test_stock_movements import assert_ledger, move, opening, race


def delete(client, headers, key, sku="P-001", *, acknowledge_unknown_stock=True, **extra):
    payload = {
        "sku": sku,
        "scope": "product_only",
        "acknowledge_unknown_stock": acknowledge_unknown_stock,
        **extra,
    }
    result = client.request("DELETE", f"{PRODUCTS}/{key}", headers=headers, json=payload)
    assert result.headers["cache-control"] == "private, no-store"
    return result


def archive(client, headers, key, *, acknowledge_unknown_stock=False):
    result = client.post(
        f"{PRODUCTS}/{key}/archive",
        headers=headers,
        json={"acknowledge_unknown_stock": acknowledge_unknown_stock},
    )
    assert result.headers["cache-control"] == "private, no-store"
    return result


def test_product_delete_requires_exact_sku_unknown_ack_and_owner(owned_product, signed):
    client, auth, _, headers, workspace, key, _ = owned_product
    wrong = {"Authorization": "Bearer " + signed(wrong_key=True).credentials}
    assert delete(client, wrong, key).status_code == 401
    assert delete(client, auth(uuid4()), key).status_code == 404
    assert delete(client, headers, key, workspace_id=str(workspace)).status_code == 422
    assert client.request("DELETE", f"{PRODUCTS}/{key}", headers=headers, json={"sku": "P-001"}).status_code == 422
    assert client.request(
        "DELETE", f"{PRODUCTS}/{key}", headers=headers,
        json={"sku": "P-001", "scope": "product_and_records"},
    ).status_code == 422
    for sku in ("p-001", "P-001 "):
        mismatch = delete(client, headers, key, sku)
        assert mismatch.status_code == 409 and mismatch.json()["code"] == "sku_mismatch"
    missing_ack = delete(client, headers, key, acknowledge_unknown_stock=False)
    assert missing_ack.status_code == 409
    assert missing_ack.json()["code"] == "unknown_stock_acknowledgement_required"
    assert missing_ack.json()["can_archive"] is True
    assert client.patch(f"{PRODUCTS}/{key}", headers=headers, json={"sku": "New"}).status_code == 200
    assert delete(client, headers, key).status_code == 409
    result = delete(client, headers, key, "New", acknowledge_unknown_stock=True)
    assert result.status_code == 200 and result.json() == {"outcome": "permanent", "ledger_retained": False}
    assert delete(client, headers, key, "New").status_code == 404
    assert client.get(PRODUCTS, headers=headers).json()["total"] == 0


@pytest.mark.parametrize("dependency", ["zero", "positive", "shipped", "sales", "supplier", "policy", "order", "receipt", "foreign_key"])
def test_product_delete_blocks_protected_dependencies_and_preserves_data(owned_product, dependency):
    client, auth, factory, headers, workspace, key, _ = owned_product
    vendor = None
    order = None
    if dependency == "zero":
        created(opening(client, headers, key, 0))
    elif dependency == "positive":
        created(opening(client, headers, key, 5))
    elif dependency == "shipped":
        created(opening(client, headers, key, 2))
        created(move(client, headers, key, "shipped", -2))
    elif dependency == "sales":
        created(client.post(SALES, headers=headers, json=values(key)))
    elif dependency in ("supplier", "policy"):
        data = setup_terms(client, headers, key)
        vendor = data["supplier_id"]
        if dependency == "policy":
            assert call(client, headers, key, data).status_code == 200
    elif dependency in ("order", "receipt"):
        vendor = supplier(client, headers)["id"]
        order = created(client.post(ORDERS, headers=headers, json=draft(vendor, str(key))))
        if dependency == "receipt":
            created(opening(client, headers, key, 0))
            assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
            created(receive(client, headers, order, {order["items"][0]["id"]: 10}))
    else:
        with factory.begin() as db:
            db.execute(text("CREATE TABLE audit_fixture (product_id uuid REFERENCES products(id) ON DELETE RESTRICT)"))
            db.execute(text("INSERT INTO audit_fixture VALUES (:key)"), {"key": key})

    assert delete(client, auth(uuid4()), key).status_code == 404
    result = delete(client, headers, key)
    assert result.status_code == 409
    body = result.json()
    if dependency in ("positive", "receipt"):
        assert body["code"] == "positive_stock" and body["can_archive"] is False
    elif dependency == "order":
        assert body["code"] == "pending_purchase_orders" and body["can_archive"] is False
    elif dependency == "supplier":
        assert body["code"] == "supplier_links_exist" and body["can_archive"] is True
        # Explicit unlink permits permanent deletion when no other history exists.
        assert client.delete(f"{SUPPLIERS}/{vendor}/products/{key}", headers=headers).status_code == 204
        assert delete(client, headers, key).status_code == 200
        with factory() as db:
            assert db.get(Product, key) is None
        return
    else:
        assert body["code"] == "protected_records" and body["can_archive"] is True

    # Product and all underlying records remain completely intact.
    assert client.get(f"{PRODUCTS}/{key}", headers=headers).status_code == 200
    with factory() as db:
        assert db.get(Product, key) is not None
        assert db.get(ProductDeletion, (workspace, key)) is None
        if dependency == "zero":
            assert db.get(InventoryBalance, (workspace, key)).on_hand == 0
            assert db.scalar(select(func.count()).select_from(StockMovement).where(StockMovement.product_id == key)) == 1
        elif dependency == "positive":
            assert db.get(InventoryBalance, (workspace, key)).on_hand == 5
        elif dependency == "shipped":
            assert db.get(InventoryBalance, (workspace, key)).on_hand == 0
            assert db.scalar(select(func.count()).select_from(StockMovement).where(StockMovement.product_id == key)) == 2
        elif dependency == "sales":
            assert db.scalar(select(DailySalesObservation.product_id).where(DailySalesObservation.product_id == key)) == key
        elif dependency == "policy":
            assert db.scalar(select(ReplenishmentPolicy.product_id).where(ReplenishmentPolicy.product_id == key)) == key
            assert db.scalar(select(SupplierProduct.product_id).where(SupplierProduct.product_id == key)) == key
        elif dependency == "order":
            assert db.scalar(select(PurchaseOrderItem.product_id).where(PurchaseOrderItem.product_id == key)) == key
        elif dependency == "receipt":
            assert db.get(InventoryBalance, (workspace, key)).on_hand == 10
            assert db.scalar(select(func.count()).select_from(StockMovement).where(StockMovement.product_id == key)) == 2


def test_archive_guards_and_restore_preserves_history_without_duplicates(owned_product):
    client, _, factory, headers, workspace, key, _ = owned_product
    # Unknown inventory requires explicit acknowledgement before archiving.
    blocked_unknown = archive(client, headers, key, acknowledge_unknown_stock=False)
    assert blocked_unknown.status_code == 409
    assert blocked_unknown.json()["code"] == "unknown_stock_acknowledgement_required"

    # Configure supplier link and policy; preserve them across archive and restore.
    data = setup_terms(client, headers, key)
    vendor = data["supplier_id"]
    assert call(client, headers, key, data).status_code == 200
    assert archive(client, headers, key, acknowledge_unknown_stock=True).status_code == 200
    with factory() as db:
        assert db.get(InventoryBalance, (workspace, key)) is None
        assert db.scalar(select(func.count()).select_from(SupplierProduct).where(SupplierProduct.product_id == key)) == 1
    assert client.post(f"{PRODUCTS}/{key}/restore", headers=headers).status_code == 200

    # Positive stock blocks archiving until reconciled to zero via stock adjustment.
    created(opening(client, headers, key, 4))
    blocked_stock = archive(client, headers, key)
    assert blocked_stock.status_code == 409 and blocked_stock.json()["code"] == "positive_stock"
    created(move(client, headers, key, "adjusted", -4, reason="Reconciled before archive"))

    # Pending PO blocks archiving until cancelled or received.
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor, str(key))))
    blocked_po = archive(client, headers, key)
    assert blocked_po.status_code == 409 and blocked_po.json()["code"] == "pending_purchase_orders"
    assert client.post(f"{ORDERS}/{order['id']}/cancel", headers=headers).status_code == 200

    # Zero stock and no pending POs allows archiving while retaining all records.
    assert archive(client, headers, key).status_code == 200
    assert client.get(f"{PRODUCTS}/{key}/movements", headers=headers).json()["total"] == 2
    assert client.get(f"{ORDERS}/{order['id']}", headers=headers).status_code == 200
    assert client.post(f"{PRODUCTS}/{key}/restore", headers=headers).status_code == 200
    with factory() as db:
        assert db.get(InventoryBalance, (workspace, key)).on_hand == 0
        assert db.scalar(select(func.count()).select_from(SupplierProduct).where(SupplierProduct.product_id == key)) == 1
        assert db.scalar(select(func.count()).select_from(StockMovement).where(StockMovement.product_id == key)) == 2
        assert db.scalar(select(func.count()).select_from(ReplenishmentPolicy).where(ReplenishmentPolicy.product_id == key)) == 1


def test_legacy_logical_deletion_marker_reports_deleted_in_purchasing(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    vendor = supplier(client, headers)["id"]
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor, str(key))))
    assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
    with factory.begin() as db:
        db.execute(update(Product).where(Product.id == key).values(is_active=False))
        db.add(ProductDeletion(workspace_id=workspace, product_id=key, deleted_by=subject))
    assert client.post(f"{PRODUCTS}/{key}/restore", headers=headers).status_code == 404
    failed = receive(client, headers, order, {order["items"][0]["id"]: 1})
    assert failed.status_code == 409
    assert failed.json()["code"] == "product_deleted"
    assert "Deleted products" in failed.json()["detail"]


def test_product_delete_races_opening(owned_product):
    client, _, factory, headers, _, key, _ = owned_product
    removal, count = race(lambda: delete(client, headers, key), lambda: opening(client, headers, key, 1))
    assert (removal.status_code, count.status_code) in ((200, 404), (409, 201))
    with factory() as db:
        if removal.status_code == 200:
            assert db.get(Product, key) is None
            assert db.scalar(select(StockMovement.product_id)) is None
        else:
            assert db.get(Product, key) is not None
            assert_ledger(factory, str(key), 1, 1)


def test_product_delete_races_supplier_link(owned_product):
    client, _, factory, headers, _, key, _ = owned_product
    vendor = supplier(client, headers)["id"]
    removal, link = race(
        lambda: delete(client, headers, key),
        lambda: client.patch(f"{SUPPLIERS}/{vendor}/products/{key}", headers=headers, json={"lead_time_days": 3}),
    )
    assert (removal.status_code, link.status_code) in ((200, 404), (409, 200))
    with factory() as db:
        if removal.status_code == 200:
            assert db.get(Product, key) is None
            assert db.scalar(select(SupplierProduct.product_id)) is None
        else:
            assert db.get(Product, key) is not None
            assert db.scalar(select(SupplierProduct.product_id)) == key
