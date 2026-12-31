from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import InventoryBalance, Product, StockMovement
from app.schemas.movements import MAX_QUANTITY
from test_catalog_api import API, PRODUCTS, catalog_clients, catalog_database, category, product

HISTORY = f"{API}/movements"


@pytest.fixture
def stock(catalog_clients):
    client, auth, sessions = catalog_clients
    subject = uuid4()
    headers = auth(subject)
    key = product(client, headers, category(client, headers)["id"])["id"]
    return client, headers, key, subject, sessions


def opening(client, headers, key, quantity=0, **fields):
    return client.post(f"{PRODUCTS}/{key}/opening-stock", headers=headers, json={
        "quantity": quantity, "reason": "Verified physical count", "idempotency_key": str(uuid4()), **fields,
    })


def move(client, headers, key, kind, delta, **fields):
    return client.post(f"{PRODUCTS}/{key}/movements", headers=headers, json={
        "movement_type": kind, "quantity_delta": delta, "idempotency_key": str(uuid4()), **fields,
    })


def assert_posted(response, amount, kind):
    assert response.status_code == 201, response.text
    movement = response.json()
    assert movement["on_hand_after"] == amount
    assert movement["movement_type"] == kind
    return movement


def assert_ledger(sessions, product_id, on_hand, size):
    key = UUID(product_id)
    with sessions() as db:
        balance = db.scalar(select(InventoryBalance.on_hand).where(InventoryBalance.product_id == key))
        count, total = db.execute(
            select(func.count(), func.sum(StockMovement.quantity_delta)).where(StockMovement.product_id == key)
        ).one()
        assert (balance, count, total) == (on_hand, size, on_hand)


def race(*operations):
    start = Barrier(len(operations), timeout=5)

    def run(operation):
        start.wait()
        return operation()

    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        return list(pool.map(run, operations))


def test_unknown_opening_zero_receipt_shipment_adjustments_and_audit(stock):
    client, headers, key, subject, sessions = stock
    for kind, delta in [("received", 1), ("shipped", -1), ("adjusted", 2)]:
        denied = move(client, headers, key, kind, delta, reason="Checked actual quantity")
        assert denied.status_code == 409
        assert "Initialize stock" in denied.json()["detail"]
    assert client.get(f"{PRODUCTS}/{key}", headers=headers).json()["on_hand"] is None
    assert_ledger(sessions, key, None, 0)
    opened = assert_posted(opening(client, headers, key), 0, "opened")
    assert opened["quantity_delta"] == 0
    assert opened["actor_subject"] == str(subject)
    assert opened["occurred_at"] == opened["created_at"]
    assert opening(client, headers, key, 1).status_code == 409

    received = assert_posted(move(client, headers, key, "received", 10, transaction_reference="DOC-1"), 10, "received")
    assert received["transaction_reference"] == "DOC-1"
    assert_posted(move(client, headers, key, "shipped", -3), 7, "shipped")
    assert_posted(move(client, headers, key, "adjusted", 2, reason="Count found extra units"), 9, "adjusted")
    assert_posted(move(client, headers, key, "adjusted", -2, reason="Confirmed damaged units"), 7, "adjusted")
    assert client.get(f"{PRODUCTS}/{key}", headers=headers).json()["on_hand"] == 7
    assert_ledger(sessions, key, 7, 5)


def test_validation_limits_and_underflow(stock):
    client, headers, key, _, sessions = stock
    for bad in (-1, 1.25, 2.0, "2", True, MAX_QUANTITY + 1):
        assert opening(client, headers, key, bad).status_code == 422
    assert opening(client, headers, key, reason="  short  ").status_code == 422
    assert opening(client, headers, key, base_unit="box").status_code == 409
    assert_posted(opening(client, headers, key, MAX_QUANTITY), MAX_QUANTITY, "opened")

    for kind, delta, fields in [
        ("opened", 0, {}), ("received", -1, {}), ("shipped", 1, {}), ("adjusted", 0, {}),
        ("adjusted", 1, {"reason": "short"}), ("received", MAX_QUANTITY + 1, {}),
        ("shipped", -MAX_QUANTITY - 1, {}), ("received", 1, {"occurred_at": "2025-01-01T00:00:00"}),
        ("received", 1, {"occurred_at": 2}), ("received", 1, {"idempotency_key": "invalid"}),
    ]:
        assert move(client, headers, key, kind, delta, **fields).status_code == 422
    assert move(client, headers, key, "shipped", -1, occurred_at="9998-01-01T00:00:00Z").status_code == 422
    assert "maximum stock" in move(client, headers, key, "received", 1).json()["detail"]
    assert_posted(move(client, headers, key, "shipped", -MAX_QUANTITY), 0, "shipped")
    denied = move(client, headers, key, "shipped", -1)
    assert denied.status_code == 409 and "Insufficient stock" in denied.json()["detail"]
    assert_ledger(sessions, key, 0, 2)


def test_scope_and_mass_assignment(catalog_clients):
    client, auth, _ = catalog_clients
    owner, other = auth(), auth()
    key = product(client, owner, category(client, owner)["id"])["id"]
    initial = assert_posted(opening(client, owner, key), 0, "opened")
    assert client.get(HISTORY).status_code == 401
    assert opening(client, {}, key).status_code == 401
    for name in ("workspace_id", "actor_subject", "on_hand_after"):
        assert move(client, owner, key, "received", 2, **{name: str(uuid4())}).status_code == 422
    assert opening(client, other, key).status_code == 404
    assert move(client, other, key, "received", 3).status_code == 404
    assert client.get(f"{PRODUCTS}/{key}/movements", headers=other).status_code == 404
    assert client.get(f"{HISTORY}/{initial['id']}", headers=other).status_code == 404
    assert client.get(HISTORY, headers=other, params={"product_id": key}).json()["total"] == 0
    assert client.patch(f"{HISTORY}/{initial['id']}", headers=owner, json={"quantity_delta": 99}).status_code == 405
    assert client.delete(f"{HISTORY}/{initial['id']}", headers=owner).status_code == 405
    reused = str(uuid4())
    other_key = product(client, other, category(client, other)["id"])["id"]
    assert_posted(move(client, owner, key, "received", 1, idempotency_key=reused), 1, "received")
    assert_posted(opening(client, other, other_key, 1, idempotency_key=reused), 1, "opened")


def test_concurrent_receipts_and_shipments(stock):
    client, headers, key, _, sessions = stock
    assert_posted(opening(client, headers, key, 2), 2, "opened")
    receipts = race(*(lambda: move(client, headers, key, "received", 1) for _ in range(5)))
    assert sorted(assert_posted(reply, reply.json()["on_hand_after"], "received")["on_hand_after"] for reply in receipts) == [3, 4, 5, 6, 7]
    shipments = race(*(lambda: move(client, headers, key, "shipped", -3) for _ in range(3)))
    assert sorted(reply.status_code for reply in shipments) == [201, 201, 409]
    assert_ledger(sessions, key, 1, 8)


def test_concurrent_initialization_posts_one_opening(stock):
    client, headers, key, _, sessions = stock
    first, second = race(lambda: opening(client, headers, key, 0), lambda: opening(client, headers, key, 3))
    assert sorted([first.status_code, second.status_code]) == [201, 409]
    assert_ledger(sessions, key, (first if first.status_code == 201 else second).json()["on_hand_after"], 1)


def test_concurrent_duplicate_key_returns_original_snapshot_even_after_archive(stock):
    client, headers, key, _, sessions = stock
    assert_posted(opening(client, headers, key, 5), 5, "opened")
    request_key = str(uuid4())
    receipt = lambda: move(client, headers, key, "received", 3, idempotency_key=request_key)
    first, second = race(receipt, receipt)
    assert assert_posted(first, 8, "received") == assert_posted(second, 8, "received")
    assert_posted(move(client, headers, key, "shipped", -1), 7, "shipped")
    # Reconcile stock to zero before archiving.
    assert_posted(move(client, headers, key, "adjusted", -7, reason="Reconciled before archive"), 0, "adjusted")
    assert client.post(f"{PRODUCTS}/{key}/archive", headers=headers).status_code == 200
    assert receipt().json() == first.json()
    assert move(client, headers, key, "received", 5, idempotency_key=request_key).status_code == 409
    assert move(client, headers, key, "received", 5).status_code == 409
    assert client.get(f"{PRODUCTS}/{key}/movements", headers=headers).json()["total"] == 4
    assert_ledger(sessions, key, 0, 4)


def test_concurrent_same_key_on_different_products_is_a_conflict(stock):
    client, headers, key, _, sessions = stock
    second_key = product(client, headers, category(client, headers, "Other")["id"], sku="SECOND")["id"]
    request_key = str(uuid4())
    a, b = race(lambda: opening(client, headers, key, 0, idempotency_key=request_key),
                lambda: opening(client, headers, second_key, 0, idempotency_key=request_key))
    assert sorted([a.status_code, b.status_code]) == [201, 409]
    assert_ledger(sessions, key, 0 if a.status_code == 201 else None, int(a.status_code == 201))
    assert_ledger(sessions, second_key, 0 if b.status_code == 201 else None, int(b.status_code == 201))


def test_archival_and_posting_share_product_lock(stock):
    client, headers, key, _, sessions = stock
    assert_posted(opening(client, headers, key, 2), 2, "opened")
    with sessions.begin() as guard, ThreadPoolExecutor(max_workers=1) as pool:
        # Hold the exact row archival updates and let a second transaction wait on it.
        guard.execute(update(Product).where(Product.id == UUID(key)).values(is_active=False))
        operation = pool.submit(move, client, headers, key, "received", 4)
        guard.commit()
        archived = operation.result(timeout=12)
    assert archived.status_code == 409 and "Archived" in archived.json()["detail"]
    assert_ledger(sessions, key, 2, 1)

    assert client.post(f"{PRODUCTS}/{key}/restore", headers=headers).status_code == 200
    # Reconcile to zero so the HTTP archive guard permits racing archive vs receipt.
    assert_posted(move(client, headers, key, "adjusted", -2, reason="Reconciled before archive"), 0, "adjusted")
    archive, receipt = race(lambda: client.post(f"{PRODUCTS}/{key}/archive", headers=headers),
                            lambda: move(client, headers, key, "received", 4))
    posted = receipt.status_code == 201
    assert (archive.status_code, receipt.status_code) in ((200, 409), (409, 201))
    if archive.status_code == 200:
        assert client.get(f"{PRODUCTS}/{key}", headers=headers).json()["is_active"] is False
        assert_ledger(sessions, key, 0, 2)
    else:
        assert client.get(f"{PRODUCTS}/{key}", headers=headers).json()["is_active"] is True
        assert_ledger(sessions, key, 4, 3)


def test_failure_after_flush_rolls_back_both_writes(stock):
    client, headers, key, _, sessions = stock
    assert_posted(opening(client, headers, key, 2), 2, "opened")

    def fail(db, _context):
        if any(isinstance(item, StockMovement) for item in db.new):
            raise SQLAlchemyError("private simulated database failure")

    replay_key = str(uuid4())
    event.listen(Session, "after_flush", fail)
    try:
        failed = move(client, headers, key, "received", 3, idempotency_key=replay_key)
    finally:
        event.remove(Session, "after_flush", fail)
    assert failed.status_code == 500 and failed.json() == {"detail": "Internal server error."}
    assert_ledger(sessions, key, 2, 1)
    assert_posted(move(client, headers, key, "received", 3, idempotency_key=replay_key), 5, "received")
    assert_ledger(sessions, key, 5, 2)


def test_history_utc_bounds_order_filters_details_and_pagination(stock):
    client, headers, key, _, _ = stock
    assert_posted(opening(client, headers, key, 0, occurred_at="2025-01-01T05:00:00+05:00"), 0, "opened")
    first = assert_posted(move(client, headers, key, "received", 3, occurred_at="2025-01-02T08:30:00+05:30"), 3, "received")
    second = assert_posted(move(client, headers, key, "received", 1, occurred_at="2025-01-02T03:00:00Z"), 4, "received")
    assert_posted(move(client, headers, key, "shipped", -1, occurred_at="2025-01-03T00:00:00Z"), 3, "shipped")
    assert first["occurred_at"] == "2025-01-02T03:00:00Z"
    assert datetime.fromisoformat(first["created_at"]).tzinfo == UTC
    params = {"product_id": key, "q": "P-001", "movement_type": "received", "page_size": 1,
              "from_at": "2025-01-02T00:00:00Z", "before_at": "2025-01-03T00:00:00Z"}
    expected = sorted((first["id"], second["id"]), reverse=True)
    for page, movement_id in enumerate(expected, 1):
        result = client.get(HISTORY, headers=headers, params={**params, "page": page}).json()
        assert result["total"] == 2 and result["page"] == page
        assert result["items"][0]["id"] == movement_id
    assert client.get(HISTORY, headers=headers, params={"q": "unmatched"}).json()["total"] == 0
    info = client.get(f"{HISTORY}/{first['id']}", headers=headers).json()
    assert (info["product_name"], info["sku"], info["base_unit"]) == ("Bolt", "P-001", "each")
    assert client.get(f"{PRODUCTS}/{key}/movements", headers=headers).json()["total"] == 4
    assert client.get(HISTORY, headers=headers, params={"before_at": "2025-01-01T00:00:00Z",
                      "from_at": "2025-01-01T00:00:00Z"}).status_code == 422
