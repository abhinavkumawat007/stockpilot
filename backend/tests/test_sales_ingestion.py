"""Synthetic sales inputs exercise real PostgreSQL transactions and ES256 auth."""

import csv
import io
import resource
import time
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from alembic import command
from sqlalchemy import event, func, select, text
from sqlalchemy.orm import Session

from app.models import DailySalesObservation, InventoryBalance, SalesImport, StockMovement
from app.schemas.sales import CSV_COLUMNS, MAX_CSV_ROWS
from test_catalog_api import API, PRODUCTS, catalog_clients, catalog_database, category, product
from test_forecast_readiness import ORIGIN, FIRST, owned_product, readiness, observation
from test_inventory_postgres import migration, category_for, product_for
from test_stock_movements import race


SALES = f"{API}/sales"
PREVIEW = f"{SALES}/imports/preview"
COMMIT = f"{SALES}/imports/commit"


def values(key, day=ORIGIN, **changes):
    return {
        "product_id": str(key), "business_date": day.isoformat(), "base_unit": "each",
        "units_sold": 0, "coverage_status": "complete", "source_kind": "customer_sales_report",
        "source_reference": "Synthetic daily report", "attested": True, "idempotency_key": str(uuid4()),
    } | changes


def csv_payload(entries, filename="daily.csv"):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=CSV_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in entries:
        writer.writerow({**row, "attested": str(row["attested"]).lower()})
    return {"filename": filename, "csv_text": output.getvalue()}


def preview(client, headers, payload):
    response = client.post(PREVIEW, headers=headers, json=payload)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def confirm(payload, result, key=None):
    return payload | {"preview_digest": result["preview_digest"], "idempotency_key": str(key or uuid4()), "confirmed": True}


def counts(factory):
    with factory() as db:
        return tuple(db.scalar(select(func.count()).select_from(model))
                     for model in (DailySalesObservation, SalesImport, StockMovement, InventoryBalance))


def test_manual_idempotency_and_readiness_transitions(owned_product):
    client, _, factory, headers, _, key, _ = owned_product
    assert readiness(client, headers, key)["verified_days"] == 0
    for i in range(27):
        response = client.post(SALES, headers=headers, json=values(key, FIRST + timedelta(days=i), units_sold=i))
        assert response.status_code == 201
        assert response.json()["provenance"] == "user_attested"
    result = readiness(client, headers, key)
    assert result["status"] == "insufficient_data" and result["verified_days"] == 27 and result["missing_days"] == 1
    payload = values(key)
    first = client.post(SALES, headers=headers, json=payload)
    assert first.status_code == 201 and first.json()["units_sold"] == 0
    assert first.headers["cache-control"] == "private, no-store"
    assert client.post(SALES, headers=headers, json=payload).json() == first.json()
    assert client.post(SALES, headers=headers, json=payload | {"units_sold": 4}).status_code == 409
    assert client.post(SALES, headers=headers, json=values(key)).status_code == 409
    result = readiness(client, headers, key)
    assert result["status"] == "ready" and result["user_attested_days"] == 28
    assert counts(factory) == (28, 0, 0, 0)


def test_manual_validation_and_tenant_denial(owned_product, signed):
    client, auth, factory, headers, workspace, key, _ = owned_product
    payload = values(key)
    for patch in ({"units_sold": -1}, {"units_sold": "1"}, {"units_sold": 1.0}, {"units_sold": True},
                  {"business_date": "2025-02-30"}, {"business_date": "20250128"},
                  {"business_date": datetime.now(UTC).date().isoformat()}, {"coverage_status": "unknown"},
                  {"source_kind": "unknown"}, {"workspace_id": str(workspace)}, {"attested": "true"}):
        response = client.post(SALES, headers=headers, json=payload | patch)
        assert response.status_code == 422, response.text
        assert response.headers["cache-control"] == "private, no-store"
    foreign = client.post(SALES, headers=auth(), json=payload)
    absent = client.post(SALES, headers=headers, json=payload | {"product_id": str(uuid4())})
    assert foreign.status_code == absent.status_code == 404
    assert foreign.json() == absent.json()
    assert client.post(SALES, json=payload).status_code == 401
    wrong = signed(wrong_key=True)
    assert client.post(SALES, headers={"Authorization": f"Bearer {wrong.credentials}"}, json=payload).status_code == 401
    assert client.post(SALES, headers=headers, json=payload | {"base_unit": "box"}).status_code == 409
    assert counts(factory) == (0, 0, 0, 0)


def test_correction_preserves_revision_and_revokes_readiness(owned_product):
    client, auth, factory, headers, _, key, _ = owned_product
    payload = csv_payload([values(key, FIRST + timedelta(days=i)) for i in range(28)])
    assert client.post(COMMIT, headers=headers, json=confirm(payload, preview(client, headers, payload))).status_code == 201
    assert readiness(client, headers, key)["status"] == "ready"
    path = f"{SALES}/{key}/{ORIGIN}/corrections"
    correction = values(key, attested=False, coverage_status="partial", units_sold=1)
    correction.pop("product_id"); correction.pop("business_date")
    correction |= {"expected_revision": 1, "correction_reason": "Daily coverage under review"}
    response = client.post(path, headers=headers, json=correction)
    assert response.status_code == 201 and response.json()["revision"] == 2
    assert response.json()["provenance"] == "unverified"
    assert client.post(path, headers=headers, json=correction).json() == response.json()
    assert client.post(path, headers=headers, json=correction | {"idempotency_key": str(uuid4())}).status_code == 409
    assert client.post(path, headers=auth(), json=correction).status_code == 404
    current = readiness(client, headers, key)
    assert current["status"] == "insufficient_data" and current["incomplete_days"] == 1 and current["verified_days"] == 27
    history_path = f"{SALES}/{key}/{ORIGIN}/revisions"
    history = client.get(history_path, headers=headers).json()
    assert [(r["revision"], r["units_sold"]) for r in history["items"]] == [(2, 1), (1, 0)]
    listed = client.get(SALES, headers=headers, params={"product_id": str(key), "from_date": ORIGIN.isoformat()}).json()
    assert listed["total"] == 1 and listed["items"][0]["revision"] == 2
    assert client.get(history_path, headers=auth()).status_code == 404
    assert counts(factory) == (29, 1, 0, 0)


def test_preview_validation_atomic_import_and_replay(owned_product):
    client, auth, factory, headers, _, key, _ = owned_product
    other = auth()
    foreign = product(client, other, category(client, other)["id"])["id"]
    payload = csv_payload([values(key), values(key), values(foreign, FIRST), values(key, FIRST, units_sold=-1)])
    result = preview(client, headers, payload)
    assert result["invalid_rows"] == 4 and result["duplicate_rows"] == 2 and result["unmatched_products"] == 1
    assert result["rows"][2]["product_name"] is None and not result["can_commit"]
    assert client.post(COMMIT, headers=headers, json=confirm(payload, result)).status_code == 409
    assert counts(factory) == (0, 0, 0, 0)
    payload = csv_payload([values(key, FIRST + timedelta(days=i)) for i in range(28)])
    result = preview(client, headers, payload)
    assert result["new_rows"] == 28 and result["explicit_zero_rows"] == 28 and result["attested_rows"] == 28
    assert counts(factory) == (0, 0, 0, 0)
    commit = confirm(payload, result)
    changed = commit | {"csv_text": payload["csv_text"].replace(",0,", ",2,", 1)}
    assert client.post(COMMIT, headers=headers, json=changed).status_code == 409
    assert client.post(COMMIT, headers=headers, json=commit | {"confirmed": False}).status_code == 422
    first = client.post(COMMIT, headers=headers, json=commit)
    assert first.status_code == 201 and first.json()["created_count"] == 28
    assert first.json() == client.post(COMMIT, headers=headers, json=commit).json()
    assert client.post(COMMIT, headers=headers, json=changed).status_code == 409
    assert readiness(client, headers, key)["status"] == "ready"
    assert client.get(f"{SALES}/imports/{first.json()['id']}", headers=other).status_code == 404
    assert "csv_text" not in first.json()
    repeated = preview(client, headers, payload)
    assert repeated["identical_rows"] == 28 and repeated["new_rows"] == 0
    assert client.post(COMMIT, headers=headers, json=confirm(payload, repeated)).json()["identical_count"] == 28
    assert counts(factory) == (28, 2, 0, 0)


def test_incomplete_unattested_and_missing_dates(owned_product):
    client, _, _, headers, _, key, _ = owned_product
    entries = [values(key, FIRST + timedelta(days=i), attested=i != 7) for i in range(28) if i != 3]
    payload = csv_payload(entries)
    assert client.post(COMMIT, headers=headers, json=confirm(payload, preview(client, headers, payload))).status_code == 201
    result = readiness(client, headers, key)
    assert result["status"] == "insufficient_data"
    assert result["verified_days"] == 26 and result["missing_days"] == 1 and result["unverified_days"] == 1
    conflict = csv_payload([values(key, FIRST, units_sold=6)])
    assessed = preview(client, headers, conflict)
    assert assessed["conflict_rows"] == 1 and not assessed["can_commit"]


def test_import_limits_and_malformed_inputs(owned_product):
    client, _, factory, headers, _, key, _ = owned_product
    for text, status in [
        ("wrong,header\n1,2", 422), (",".join(CSV_COLUMNS) + "\n", 422),
        (",".join(CSV_COLUMNS) + '\n"unterminated', 422),
        ("x" * (262144 + 1), 413),
        (csv_payload([values(key)] * (MAX_CSV_ROWS + 1))["csv_text"], 413),
    ]:
        result = client.post(PREVIEW, headers=headers, json={"filename": "report.csv", "csv_text": text})
        assert result.status_code == status, result.text
        assert result.headers["cache-control"] == "private, no-store"
    assert counts(factory) == (0, 0, 0, 0)


def test_concurrent_imports_and_transaction_rollback(owned_product, catalog_database):
    client, _, factory, headers, _, key, _ = owned_product
    payload = csv_payload([values(key, FIRST), values(key, FIRST + timedelta(days=1))])
    data = confirm(payload, preview(client, headers, payload))
    first, second = race(lambda: client.post(COMMIT, headers=headers, json=data),
                         lambda: client.post(COMMIT, headers=headers, json=data))
    assert first.status_code == second.status_code == 201 and first.json() == second.json()
    pending = csv_payload([values(key, ORIGIN)])
    assessed = preview(client, headers, pending)
    first, second = race(lambda: client.post(COMMIT, headers=headers, json=confirm(pending, assessed)),
                         lambda: client.post(COMMIT, headers=headers, json=confirm(pending, assessed)))
    assert sorted([first.status_code, second.status_code]) == [201, 409]
    assert counts(factory) == (3, 2, 0, 0)
    extra = csv_payload([values(key, FIRST + timedelta(days=3))])
    commit = confirm(extra, preview(client, headers, extra))
    def fail(_conn, _cursor, statement, _params, _context, _many):
        if "INSERT INTO daily_sales_observations" in statement:
            raise RuntimeError("synthetic database failure")
    event.listen(catalog_database, "before_cursor_execute", fail)
    try:
        response = client.post(COMMIT, headers=headers, json=commit)
        assert response.status_code == 500 and "synthetic" not in response.text
    finally:
        event.remove(catalog_database, "before_cursor_execute", fail)
    assert counts(factory) == (3, 2, 0, 0)
    assert client.post(COMMIT, headers=headers, json=commit).status_code == 201


def test_maximum_import_and_readiness_performance(owned_product):
    client, _, factory, headers, _, key, _ = owned_product
    rows = [values(key, ORIGIN - timedelta(days=i), units_sold=i % 12) for i in range(MAX_CSV_ROWS)]
    payload = csv_payload(rows)
    clock = time.perf_counter()
    assessed = preview(client, headers, payload)
    validation_seconds = time.perf_counter() - clock
    assert assessed["new_rows"] == MAX_CSV_ROWS
    clock = time.perf_counter()
    result = client.post(COMMIT, headers=headers, json=confirm(payload, assessed))
    commit_seconds = time.perf_counter() - clock
    assert result.status_code == 201 and result.json()["created_count"] == MAX_CSV_ROWS
    clock = time.perf_counter()
    assert readiness(client, headers, key)["status"] == "ready"
    readiness_seconds = time.perf_counter() - clock
    print(f"Sales import benchmark: rows={MAX_CSV_ROWS}; bytes={len(payload['csv_text'].encode())}; "
          f"preview={validation_seconds:.6f}s; commit={commit_seconds:.6f}s; readiness={readiness_seconds:.6f}s; "
          f"process_peak_rss_mib={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.2f}")
    assert counts(factory) == (MAX_CSV_ROWS, 1, 0, 0)


def test_ingestion_migration_preserves_legacy_and_guards_audit_history(migration):
    connection, config = migration
    command.upgrade(config, "0005_daily_sales")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        cat = category_for(db)
        item = product_for(db, cat)
        workspace, key, subject = item.workspace_id, item.id, cat.workspace.owner_subject
        db.commit()
    connection.execute(text("""
        INSERT INTO daily_sales_observations
            (workspace_id, product_id, business_date, revision, base_unit, units_sold, coverage_status,
             source_kind, source_reference, verified_by_subject, verified_at, idempotency_key, request_hash)
        VALUES (:workspace, :product, :day, 1, 'each', 0, 'complete', 'customer_sales_report',
                'legacy report', :subject, :verified, :key, :hash)
    """), {"workspace": workspace, "product": key, "day": ORIGIN, "subject": subject,
           "verified": datetime(2025, 2, 1, tzinfo=UTC), "key": uuid4(), "hash": "a" * 64})
    legacy = connection.execute(text("SELECT * FROM daily_sales_observations")).one()
    command.upgrade(config, "head")
    assert connection.execute(text("SELECT * FROM daily_sales_observations")).one()[:len(legacy)] == legacy
    command.check(config)
    command.downgrade(config, "0005_daily_sales")
    assert connection.execute(text("SELECT * FROM daily_sales_observations")).one() == legacy
    command.upgrade(config, "head")
    with Session(connection, join_transaction_mode="create_savepoint") as db:
        from app.schemas.sales import CsvCommit
        from app.services.sales_imports import commit_import, preview_import
        from app.schemas.sales import CsvUpload
        payload = csv_payload([values(key, FIRST)])
        assessed = preview_import(db, workspace, CsvUpload(**payload))
        batch = commit_import(db, workspace, subject, CsvCommit(**confirm(payload, assessed.model_dump())))
    assert connection.scalar(text("SELECT count(*) FROM daily_sales_observations")) == 2
    from sqlalchemy.exc import IntegrityError
    for statement in ("UPDATE sales_imports SET filename='changed.csv'", "DELETE FROM sales_imports"):
        with pytest.raises(IntegrityError), connection.begin_nested():
            connection.execute(text(statement))
    with pytest.raises(RuntimeError, match="Sales ingestion history exists"):
        command.downgrade(config, "0005_daily_sales")
    assert connection.scalar(text("SELECT id FROM sales_imports")) == batch.id
    assert connection.scalar(text("SELECT count(*) FROM daily_sales_observations")) == 2
