"""Forecast readiness uses only verified customer sales in isolated PostgreSQL."""

import time
from datetime import UTC, date, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from alembic import command
from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import DailySalesObservation, InventoryBalance, Product, StockMovement, Workspace
from app.schemas.movements import MAX_QUANTITY
from app.services.forecasting import completed_origin, evaluate_readiness
from test_catalog_api import API, PRODUCTS, WORKSPACE, catalog_clients, catalog_database, category, product
from test_inventory_postgres import assert_rejected, category_for, migration, movement_for, product_for, session
from test_purchasing import ORDERS, created, draft, receive, supplier
from test_stock_movements import move, opening


READINESS = f"{API}/forecasts/readiness"
ORIGIN = date(2025, 1, 28)
FIRST = ORIGIN - timedelta(days=27)
VERIFIED_AT = datetime(2025, 2, 1, tzinfo=UTC)


def observation(workspace_id, product_id, subject, day, **changes):
    values = {
        "workspace_id": workspace_id, "product_id": product_id, "business_date": day,
        "revision": 1, "base_unit": "each", "business_timezone": "UTC",
        "units_sold": 0, "coverage_status": "complete", "source_kind": "customer_sales_report",
        "source_reference": "synthetic verified daily report", "verified_by_subject": subject,
        "verified_at": VERIFIED_AT, "idempotency_key": uuid4(), "request_hash": "a" * 64,
    }
    return DailySalesObservation(**(values | changes))


@pytest.fixture
def owned_product(catalog_clients):
    client, auth, factory = catalog_clients
    subject = uuid4()
    headers = auth(subject)
    key = product(client, headers, category(client, headers)["id"])["id"]
    workspace = client.get(WORKSPACE, headers=headers).json()["id"]
    return client, auth, factory, headers, UUID(workspace), UUID(key), subject


def readiness(client, headers, product_id, origin=ORIGIN):
    params = {"product_id": str(product_id)}
    if origin is not None:
        params["forecast_origin"] = origin.isoformat()
    response = client.get(READINESS, headers=headers, params=params)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def insert_days(factory, workspace, key, subject, dates, **changes):
    with factory.begin() as db:
        db.add_all([observation(workspace, key, subject, day, **changes) for day in dates])


def test_existing_movements_and_purchases_never_create_sales(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    assert opening(client, headers, key, 100).status_code == 201
    for i in range(28):
        assert move(client, headers, key, "shipped", -1,
                    occurred_at=f"{FIRST + timedelta(days=i)}T12:00:00Z").status_code == 201
    assert move(client, headers, key, "received", 4).status_code == 201
    assert move(client, headers, key, "adjusted", 2, reason="Verified stock adjustment").status_code == 201
    vendor = supplier(client, headers)
    order = created(client.post(ORDERS, headers=headers, json=draft(vendor["id"], str(key), quantity=2)))
    assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
    assert receive(client, headers, order, {order["items"][0]["id"]: 2}).status_code == 201
    result = readiness(client, headers, key)
    assert result["status"] == "insufficient_data"
    assert result["reason_codes"] == ["sales_history_unavailable"]
    assert result["verified_days"] == 0 and result["missing_days"] == 28
    assert result["coverage_start"] is None and result["coverage_end"] is None
    assert result["next_action"] == "import_verified_sales"
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(DailySalesObservation)) == 0
        assert db.scalar(select(InventoryBalance.on_hand).where(InventoryBalance.product_id == key)) == 80


def test_exact_verified_28_days_zero_quantity_and_no_records_exposed(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=i) for i in range(28)])
    result = readiness(client, headers, key)
    assert result == {
        "product_id": str(key), "forecast_origin": ORIGIN.isoformat(), "business_timezone": "UTC",
        "status": "ready", "required_history_days": 28, "forecast_horizon_days": 28,
        "verified_days": 28, "user_attested_days": 0, "recorded_verification_days": 28, "missing_days": 0, "incomplete_days": 0, "unverified_days": 0,
        "unit_mismatch_days": 0, "invalid_days": 0,
        "coverage_start": FIRST.isoformat(), "coverage_end": ORIGIN.isoformat(),
        "reason_codes": [], "next_action": "none",
    }
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(DailySalesObservation)) == 28
        assert db.scalar(select(func.count()).select_from(StockMovement)) == 0
    change = client.patch(f"{PRODUCTS}/{key}", headers=headers, json={"base_unit": "box"})
    assert change.status_code == 409
    assert "sales" in change.json()["detail"]


def test_gaps_incomplete_unverified_unit_mismatch_and_outside_window(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    insert_days(factory, workspace, key, subject,
                [FIRST + timedelta(days=i) for i in range(28) if i not in (2, 5, 6, 7)])
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=5)],
                coverage_status="partial", units_sold=4)
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=6)],
                source_kind="unknown", source_reference=None, verified_at=None, verified_by_subject=None)
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=7)], base_unit="box")
    insert_days(factory, workspace, key, subject, [FIRST - timedelta(days=1), ORIGIN + timedelta(days=1)])
    result = readiness(client, headers, key)
    assert result["status"] == "insufficient_data"
    assert (result["verified_days"], result["missing_days"], result["incomplete_days"],
            result["unverified_days"], result["unit_mismatch_days"]) == (24, 1, 1, 1, 1)
    assert result["reason_codes"] == ["missing_dates", "incomplete_coverage", "unverified_provenance", "unit_mismatch"]
    assert result["coverage_start"] == FIRST.isoformat() and result["coverage_end"] == ORIGIN.isoformat()
    assert result["next_action"] == "resolve_sales_observations"


def test_latest_correction_can_invalidate_and_restore_verified_coverage(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=i) for i in range(28)])
    insert_days(factory, workspace, key, subject, [ORIGIN], revision=2, previous_revision=1,
                correction_reason="Report completeness under review", coverage_status="unknown",
                units_sold=None, verified_by_subject=None, verified_at=None)
    result = readiness(client, headers, key)
    assert (result["verified_days"], result["missing_days"], result["incomplete_days"]) == (27, 0, 1)
    insert_days(factory, workspace, key, subject, [ORIGIN], revision=3, previous_revision=2,
                correction_reason="Corrected verified report", units_sold=3)
    assert readiness(client, headers, key)["status"] == "ready"
    with factory() as db:
        history = db.scalars(select(DailySalesObservation)
                             .where(DailySalesObservation.business_date == ORIGIN)
                             .order_by(DailySalesObservation.revision)).all()
        assert [row.units_sold for row in history] == [0, None, 3]


def test_forecast_readiness_workspace_security_and_query_validation(owned_product, signed):
    client, auth, factory, headers, workspace, key, subject = owned_product
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=i) for i in range(28)])
    params = {"product_id": str(key), "forecast_origin": ORIGIN.isoformat()}
    outsider = auth()
    with factory() as db:
        before = db.scalar(select(func.count()).select_from(Workspace))
    foreign = client.get(READINESS, headers=outsider, params=params)
    unknown = client.get(READINESS, headers=headers, params=params | {"product_id": str(uuid4())})
    assert foreign.status_code == unknown.status_code == 404
    assert foreign.json() == unknown.json() == {"detail": "Product not found."}
    assert foreign.headers["cache-control"] == unknown.headers["cache-control"] == "private, no-store"
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Workspace)) == before
    for credentials in (None, signed(wrong_key=True), signed(exp=int(time.time()) - 60), signed(aud="invalid")):
        h = {} if credentials is None else {"Authorization": f"Bearer {credentials.credentials}"}
        response = client.get(READINESS, headers=h, params=params)
        assert response.status_code == 401
        assert response.headers["cache-control"] == "private, no-store"
    for changes in ({"workspace_id": str(workspace)}, {"product_id": "invalid"}, {"forecast_origin": "20250128"},
                    {"forecast_origin": "2025-02-30"}, {"forecast_origin": datetime.now(UTC).date().isoformat()},
                    {"forecast_origin": "9999-01-01"}, {"forecast_origin": "0001-01-01"}):
        response = client.get(READINESS, headers=headers, params=params | changes)
        assert response.status_code == 422
        assert response.headers["cache-control"] == "private, no-store"
    assert readiness(client, headers, key, None)["forecast_origin"] == (
        datetime.now(UTC).date() - timedelta(days=1)).isoformat()


def test_utc_business_day_boundary_and_invalid_repository_input():
    near_midnight = datetime(2025, 1, 29, 2, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    assert completed_origin(None, near_midnight) == date(2025, 1, 27)
    with pytest.raises(HTTPException) as error:
        completed_origin(date(2025, 1, 28), near_midnight)
    assert error.value.status_code == 422
    wk, pr, owner = uuid4(), uuid4(), uuid4()
    bad = observation(wk, pr, owner, ORIGIN, units_sold=-1)
    result = evaluate_readiness(pr, "each", ORIGIN, [bad], VERIFIED_AT)
    assert result.invalid_days == 1 and result.status == "insufficient_data"
    with pytest.raises(ValueError, match="unique"):
        evaluate_readiness(pr, "each", ORIGIN, [bad, bad], VERIFIED_AT)


def test_db_constraints_and_immutable_revisions(session):
    category = category_for(session)
    product = product_for(session, category)
    workspace, key, subject = product.workspace_id, product.id, category.workspace.owner_subject
    base = observation(workspace, key, subject, ORIGIN, units_sold=0)
    session.add(base)
    session.flush()
    session.refresh(base)
    assert base.units_sold == 0
    base_key = base.idempotency_key
    session.expunge(base)
    assert_rejected(session, observation(workspace, key, subject, ORIGIN), "daily_sales_observations_pkey")
    cases = [
        ({"units_sold": -1}, "ck_daily_sales_quantity"),
        ({"units_sold": MAX_QUANTITY + 1}, "ck_daily_sales_quantity"),
        ({"units_sold": None}, "ck_daily_sales_coverage"),
        ({"coverage_status": "unknown"}, "ck_daily_sales_coverage"),
        ({"source_kind": "unknown"}, "ck_daily_sales_verification"),
        ({"source_reference": None}, "ck_daily_sales_verification"),
        ({"verified_at": datetime(2025, 1, 1, 12, tzinfo=UTC)}, "ck_daily_sales_verification"),
        ({"business_timezone": "Asia/Kolkata"}, "ck_daily_sales_timezone"),
        ({"idempotency_key": base_key}, "uq_daily_sales_workspace_key"),
        ({"revision": 3, "previous_revision": 2, "correction_reason": "Missing predecessor"}, "fk_daily_sales_previous_revision"),
    ]
    for changes, constraint in cases:
        assert_rejected(session, observation(workspace, key, subject, FIRST, **changes), constraint)
    other = category_for(session, name="Other workspace")
    assert_rejected(session, observation(other.workspace_id, key, other.workspace.owner_subject, FIRST),
                    "fk_daily_sales_product")
    assert_rejected(session, observation(workspace, key, other.workspace.owner_subject, FIRST),
                    "fk_daily_sales_verifier")
    for statement in ("UPDATE daily_sales_observations SET units_sold = 2", "DELETE FROM daily_sales_observations"):
        with pytest.raises(IntegrityError) as error, session.begin_nested():
            session.execute(text(statement))
        assert error.value.orig.diag.constraint_name == "ck_daily_sales_immutable"


def test_additive_migration_preserves_business_rows_and_guards_downgrade(migration):
    connection, config = migration
    command.upgrade(config, "0004_purchasing")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        category = category_for(db)
        product = product_for(db, category)
        db.add(InventoryBalance(product=product, on_hand=5))
        movement = movement_for(product, delta=5, actor_subject=category.workspace.owner_subject)
        db.add(movement)
        db.flush()
        workspace, key, subject, movement_id = product.workspace_id, product.id, category.workspace.owner_subject, movement.id
        db.commit()
    command.upgrade(config, "head")
    assert connection.scalar(text("SELECT count(*) FROM daily_sales_observations")) == 0
    assert connection.scalar(text("SELECT on_hand FROM inventory_balances WHERE product_id=:key"), {"key": key}) == 5
    command.check(config)
    command.downgrade(config, "0004_purchasing")
    assert connection.scalar(text("SELECT quantity_delta FROM stock_movements WHERE id=:key"), {"key": movement_id}) == 5
    assert connection.scalar(text("SELECT to_regprocedure('daily_sales_reject_mutation()')")) is None
    command.upgrade(config, "head")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        db.add(observation(workspace, key, subject, ORIGIN))
        db.commit()
    with pytest.raises(RuntimeError, match="Daily sales history exists"):
        command.downgrade(config, "0004_purchasing")
    assert connection.scalar(text("SELECT count(*) FROM daily_sales_observations")) == 1
    assert connection.scalar(text("SELECT on_hand FROM inventory_balances WHERE product_id=:key"), {"key": key}) == 5
