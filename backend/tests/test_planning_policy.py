"""Isolated policy approvals, dated supply, conflicts and repeatable snapshots."""
from datetime import UTC, date, datetime, timedelta
import resource
from statistics import median
from time import perf_counter
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ReplenishmentPolicy, Supplier
from app.services.planning_policy import calendar_delivery_date
from test_catalog_api import API, catalog_clients, catalog_database
from test_forecast_readiness import insert_days, owned_product
from test_inventory_postgres import migration, category_for, product_for
from test_purchasing import ORDERS, SUPPLIERS, created, draft, receive, supplier
from test_replenishment import URL, read
from test_stock_movements import move, opening, race

POLICY = API + "/replenishment/policies"
SCHEDULE = API + "/replenishment/inbound"


def setup_terms(client, headers, key, days=0, name="Linked"):
    vendor = supplier(client, headers, name)["id"]
    path = f"{SUPPLIERS}/{vendor}/products/{key}"
    assert client.patch(path, headers=headers, json={"lead_time_days": days, "minimum_order_quantity": 2}).status_code == 200
    terms = next(t for t in read(client, headers, key)["suppliers"] if t["supplier_id"] == vendor)
    return dict(supplier_id=vendor, base_unit="each", terms_updated_at=terms["terms_updated_at"],
                lead_time_basis="calendar_days", review_days=7, order_multiple=3, safety_stock_units=0,
                reservation_mode="owner_attests_no_reservations", approved=True, expected_revision=0)


def call(client, headers, key, body=None, path=POLICY):
    r = client.request("PUT" if body is not None else "GET", path, headers=headers,
                       params={"product_id": str(key)}, json=body)
    assert r.headers["cache-control"] == "private, no-store"
    return r


def test_calendar_boundaries():
    assert calendar_delivery_date(date(2024, 2, 28), 1) == date(2024, 2, 29)
    assert calendar_delivery_date(date(2024, 3, 29), 2) == date(2024, 3, 31)
    assert calendar_delivery_date(date(2025, 12, 31), 1) == date(2026, 1, 1)
    assert calendar_delivery_date(date(2025, 3, 1), 0) == date(2025, 3, 1)
    for invalid in (-1, True, 3651):
        with pytest.raises(ValueError):
            calendar_delivery_date(date.today(), invalid)


def test_explicit_approval_and_attestation(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    today = datetime.now(UTC).date()
    insert_days(factory, workspace, key, subject, [today - timedelta(days=i) for i in range(1, 29)],
                verified_at=datetime.now(UTC))
    created(opening(client, headers, str(key), 0))
    assert call(client, headers, key).json()["policy"] is None
    data = setup_terms(client, headers, key)
    setup_terms(client, headers, key, None, "Other supplier")
    assert "supplier_choice_required" in read(client, headers, key)["reason_codes"]
    initial = call(client, headers, key, data | {"reservation_mode": "strict"})
    assert initial.status_code == 200 and initial.json()["policy"]["revision"] == 1
    assert read(client, headers, key)["reason_codes"] == ["reservations_untracked"]
    assert call(client, headers, key, data).status_code == 409
    assert call(client, headers, key, data | {"expected_revision": 1, "lead_time_basis": "business_days"}).status_code == 200
    business = read(client, headers, key)
    assert business["estimated_delivery_date"] is None
    assert business["reason_codes"] == ["business_calendar_unavailable"]
    approved = call(client, headers, key, data | {"expected_revision": 2}).json()
    assert approved == call(client, headers, key).json()
    assert approved["policy"]["approved_by"] == str(subject)
    assert approved["policy"]["minimum_order_quantity"] == 2
    current = read(client, headers, key)
    assert current["status"] == "ready" and current["reason_codes"] == []
    assert current["policy_revision"] == 3 and current["preferred_supplier_id"] == data["supplier_id"]
    assert current["estimated_delivery_date"] == today.isoformat()
    assert current["planning_stock_basis"] == "owner_attested_on_hand"
    assert current["reserved_units"] is current["available_to_promise"] is current["inventory_position"] is None
    with factory() as db:
        assert db.query(ReplenishmentPolicy).count() == 3
        with pytest.raises(IntegrityError):
            db.execute(text("UPDATE replenishment_policies SET review_days=1"))


def test_validation_and_scope(owned_product, signed):
    client, auth, _, headers, _, key, _ = owned_product
    other = auth()
    data = setup_terms(client, headers, key, None)
    for path, body in [(POLICY, None), (SCHEDULE, None), (POLICY, data)]:
        for identity, expected in [({}, 401), (other, 404),
                                   ({"Authorization": "Bearer " + signed(wrong_key=True).credentials}, 401)]:
            assert call(client, identity, key, body, path).status_code == expected
        assert call(client, headers, uuid4(), body, path).status_code == 404
    assert client.get(POLICY, headers=headers, params={"product_id": str(key), "workspace_id": str(uuid4())}).status_code == 422
    assert call(client, headers, key, data).status_code == 409
    foreign = supplier(client, other)["id"]
    assert call(client, headers, key, data | {"supplier_id": foreign}).status_code == 404
    unlinked = supplier(client, headers, "Unlinked")["id"]
    assert call(client, headers, key, data | {"supplier_id": unlinked}).status_code == 409
    data = setup_terms(client, headers, key, 2, "Valid")
    for change in [{"review_days": 0}, {"order_multiple": 0}, {"order_multiple": True}, {"approved": 1},
                   {"safety_stock_units": -1}, {"approved": False}, {"reservation_mode": "assume_zero"},
                   {"minimum_order_quantity": 1}, {"workspace_id": str(uuid4())}, {"lead_time_basis": "unknown"}]:
        assert call(client, headers, key, data | change).status_code == 422
    assert call(client, headers, key, data | {"base_unit": "case"}).status_code == 409
    assert client.post(f"{SUPPLIERS}/{data['supplier_id']}/archive", headers=headers).status_code == 200
    assert call(client, headers, key, data).status_code == 409
    assert call(client, headers, key).json()["policy"] is None


def test_terms_reapproval_and_racing_writes(owned_product):
    client, _, _, headers, _, key, _ = owned_product
    first = setup_terms(client, headers, key, 10)
    second = setup_terms(client, headers, key, 1, "Faster")
    assert call(client, headers, key, first).status_code == 200
    assert read(client, headers, key)["preferred_supplier_id"] == first["supplier_id"]
    path = f"{SUPPLIERS}/{first['supplier_id']}/products/{key}"
    assert client.patch(path, headers=headers, json={"lead_time_days": 9}).status_code == 200
    stale = read(client, headers, key)
    assert "terms_changed" in stale["reason_codes"] and stale["policy_status"] == "stale"
    assert call(client, headers, key, first | {"expected_revision": 1}).status_code == 409
    assert client.delete(path, headers=headers).status_code == 204
    assert "supplier_unlinked" in read(client, headers, key)["reason_codes"]
    changes = second | {"expected_revision": 1}
    results = race(lambda: call(client, headers, key, changes),
                   lambda: call(client, headers, key, changes | {"review_days": 3}))
    assert sorted(r.status_code for r in results) == [200, 409]
    assert read(client, headers, key)["policy_revision"] == 2


def test_schedule_and_interleaved_writes(owned_product, catalog_database):
    client, _, _, headers, _, key, _ = owned_product
    data = setup_terms(client, headers, key)
    vendor = data["supplier_id"]
    created(opening(client, headers, str(key), 2))
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor, str(key), expected_delivery_date=None)))
    path = f"{ORDERS}/{order['id']}"
    schedule = lambda: call(client, headers, key, path=SCHEDULE).json()
    assert schedule()["lines"] == []
    assert client.post(path + "/submit", headers=headers).status_code == 200

    def during_read(write):
        ran = False

        def interleave(_conn, _cursor, sql, *_):
            nonlocal ran
            if not ran and "inventory_balances" in sql:
                ran = True
                assert write().status_code in (200, 201)

        event.listen(catalog_database, "after_cursor_execute", interleave)
        try:
            before = read(client, headers, key)
            assert ran
            return before
        finally:
            event.remove(catalog_database, "after_cursor_execute", interleave)

    assert during_read(lambda: call(client, headers, key, data))["policy_revision"] is None
    assert during_read(lambda: move(client, headers, str(key), "received", 1))["on_hand"] == 2
    quantities = {order["items"][0]["id"]: 3}
    token = uuid4()
    before = during_read(lambda: receive(client, headers, order, quantities, token))
    assert before["on_hand"] == 3 and before["inbound"]["confirmed_units"] == "10"
    created(receive(client, headers, order, quantities, token))
    assert schedule()["lines"] == [dict(order_id=order["id"], supplier_id=vendor, status="partially_received",
                                        base_unit="each", ordered_quantity=10, received_quantity=3,
                                        cancelled_quantity=0, outstanding_quantity=7, expected_delivery_date=None,
                                        delivery_status="unknown")]
    assert during_read(lambda: client.post(path + "/cancel", headers=headers))["inbound"]["confirmed_units"] == "7"
    assert schedule()["lines"] == []
    other = created(client.post(ORDERS, headers=headers, json=draft(vendor, str(key), reference="New")))
    assert client.post(f"{ORDERS}/{other['id']}/submit", headers=headers).status_code == 200
    assert schedule()["lines"][0]["delivery_status"] == "overdue"
    created(receive(client, headers, other, {other["items"][0]["id"]: 10}))
    assert schedule()["lines"] == []
    assert during_read(lambda: client.post(f"{SUPPLIERS}/{vendor}/archive", headers=headers))["policy_status"] == "approved"
    stale = read(client, headers, key)
    assert stale["policy_status"] == "stale" and "supplier_inactive" in stale["reason_codes"]


def test_policy_migration_preserves_records(migration):
    connection, config = migration
    command.upgrade(config, "0006_sales_ingestion")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        category = category_for(db)
        key = product_for(db, category).id
        workspace = category.workspace.id
        owner = category.workspace.owner_subject
        vendor = Supplier(workspace_id=workspace, name="Vendor")
        db.add(vendor)
        db.flush()
        supplier_id = vendor.id
        db.commit()
    command.upgrade(config, "head")
    assert connection.scalar(text("SELECT count(*) FROM replenishment_policies")) == 0
    command.downgrade(config, "0006_sales_ingestion")
    assert connection.scalar(text("SELECT id FROM products")) == key
    command.upgrade(config, "head")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        db.add(ReplenishmentPolicy(workspace_id=workspace, product_id=key, supplier_id=supplier_id,
            base_unit="each", terms_updated_at=datetime.now(UTC), lead_time_days=0, minimum_order_quantity=1,
            lead_time_basis="calendar_days", review_days=1, safety_stock_units=0, order_multiple=1,
            reservation_mode="strict", approved_by=owner, revision=1))
        db.commit()
    with pytest.raises(RuntimeError, match="Policy history exists"):
        command.downgrade(config, "0006_sales_ingestion")


def test_planning_performance(owned_product, catalog_database):
    client, _, factory, headers, workspace, key, subject = owned_product
    data = setup_terms(client, headers, key)
    created(opening(client, headers, str(key), 8))
    today = datetime.now(UTC).date()
    insert_days(factory, workspace, key, subject, [today - timedelta(days=i) for i in range(1, 29)], verified_at=datetime.now(UTC))
    order = created(client.post(ORDERS, headers=headers, json=draft(data["supplier_id"], str(key))))
    assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
    statements = []

    def trace(_conn, _cursor, sql, *_):
        statements.append(sql.split()[0])

    event.listen(catalog_database, "before_cursor_execute", trace)
    try:
        for path, write in [(POLICY, True), (POLICY, False), (SCHEDULE, False), (URL, False)]:
            times, counts, sizes = [], [], []
            for i in range(20):
                statements.clear()
                start = perf_counter()
                r = call(client, headers, key, data | {"expected_revision": i} if write else None, path)
                times.append((perf_counter() - start) * 1000)
                assert r.status_code == 200
                if not write:
                    assert set(statements) <= {"SELECT", "WITH", "SET"}
                counts.append(len(statements))
                sizes.append(len(r.content))
            print(f"{path} write={write} median={median(times):.3f}ms statements={median(counts)} "
                  f"bytes={median(sizes)} peak={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.2f}MiB")
    finally:
        event.remove(catalog_database, "before_cursor_execute", trace)
