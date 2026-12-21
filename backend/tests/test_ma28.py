"""MA(28) contract, statement snapshots and measured local API costs."""
from datetime import date, timedelta
import resource
from statistics import median
from time import perf_counter
from uuid import uuid4

from sqlalchemy import event

from app.schemas.movements import MAX_QUANTITY
from app.schemas.sales import CsvCommit
from app.services.sales_imports import commit_import
from test_catalog_api import catalog_clients, catalog_database
from test_forecast_readiness import FIRST, ORIGIN, insert_days, owned_product, readiness
from test_sales_ingestion import confirm, csv_payload, preview, values

URL = "/api/v1/forecasts"


def forecast(client, headers, key, origin=ORIGIN):
    response = client.get(URL, params={"product_id": str(key), "forecast_origin": origin.isoformat()}, headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def test_effective_window_dates_fraction_and_determinism(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    origin = date(2024, 12, 20)
    start = origin - timedelta(days=27)
    insert_days(factory, workspace, key, subject, [start + timedelta(days=i) for i in range(28)])
    insert_days(factory, workspace, key, subject, [start - timedelta(days=1), origin + timedelta(days=1)], units_sold=99)
    assert forecast(client, headers, key, origin)["forecast"]["average_daily_units"] == 0
    insert_days(factory, workspace, key, subject, [origin], revision=2, previous_revision=1,
                correction_reason="Updated quantity", units_sold=15)
    response = forecast(client, headers, key, origin)
    assert response["historical_observation_count"] == response["recorded_verification_days"] == 28
    assert response["source_day_counts"] == {"customer_sales_report": 28}
    assert response["coverage_start"] == start.isoformat() and response["coverage_end"] == origin.isoformat()
    f = response["forecast"]
    assert f["historical_units_sold"] == f["total_predicted_units"] == "15"
    assert f["average_daily_units"] == 15 / 28
    assert f["predictions"] == [
        {"horizon_step": i, "target_date": (origin + timedelta(days=i)).isoformat(), "base_unit": "each", "predicted_units": 15 / 28}
        for i in range(1, 29)]
    assert forecast(client, headers, key, origin)["forecast"] == f


def test_missing_and_unverified_history(owned_product):
    client, _, factory, headers, workspace, key, subject = owned_product
    assert forecast(client, headers, key)["reason_codes"] == ["sales_history_unavailable"]
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=i) for i in range(28) if i != 10])
    partial = forecast(client, headers, key)
    assert partial["forecast"] is None and partial["verified_days"] == 27 and partial["missing_days"] == 1
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=10)], verified_at=None, verified_by_subject=None)
    result = forecast(client, headers, key)
    assert result["forecast"] is None and result["reason_codes"] == ["unverified_provenance"]
    baseline = readiness(client, headers, key)
    assert baseline == {k: result[k] for k in baseline}


def test_statement_snapshot_during_concurrent_commit(owned_product, catalog_database):
    client, _, factory, headers, workspace, key, subject = owned_product
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=i) for i in range(27)])
    def interleave(write):
        def committed(_conn, _cursor, sql, *_):
            if sql.startswith("WITH owned_product"):
                # A separate connection commits after SELECT, before ORM consumption.
                write()
        event.listen(catalog_database, "after_cursor_execute", committed)
        try:
            return forecast(client, headers, key)
        finally:
            event.remove(catalog_database, "after_cursor_execute", committed)
    payload = csv_payload([values(key, ORIGIN, units_sold=7)])
    confirmed = CsvCommit(**confirm(payload, preview(client, headers, payload)))

    def accept_import():
        with factory() as db:
            commit_import(db, workspace, subject, confirmed)

    before = interleave(accept_import)
    assert before["forecast"] is None and before["missing_days"] == 1
    ready = interleave(lambda: insert_days(factory, workspace, key, subject, [ORIGIN], revision=2,
                       previous_revision=1, correction_reason="Under review", coverage_status="partial", units_sold=None))
    assert ready["user_attested_days"] == 1 and ready["recorded_verification_days"] == 27
    assert ready["verified_days"] == 28 and ready["forecast"]["total_predicted_units"] == "7"
    assert forecast(client, headers, key)["reason_codes"] == ["incomplete_coverage"]


def test_security_errors_and_db_failure(owned_product, signed, catalog_database):
    client, auth, _, headers, _, key, _ = owned_product
    for h, params, status in [
        ({}, {"product_id": str(key)}, 401),
        ({"Authorization": "Bearer " + signed(wrong_key=True).credentials}, {"product_id": str(key)}, 401),
        (auth(), {"product_id": str(key)}, 404), (headers, {"product_id": str(uuid4())}, 404),
        (headers, {}, 422), (headers, {"product_id": "invalid"}, 422),
        (headers, {"product_id": str(key), "forecast_origin": "9999-01-01"}, 422),
        (headers, {"product_id": str(key), "workspace_id": str(uuid4())}, 422),
    ]:
        response = client.get(URL, headers=h, params=params)
        assert response.status_code == status and response.headers["cache-control"] == "private, no-store"
    def fail(*args):
        raise RuntimeError("synthetic internal failure")
    event.listen(catalog_database, "before_cursor_execute", fail)
    try:
        response = client.get(URL, headers=headers, params={"product_id": str(key)})
        assert response.status_code == 500 and response.json() == {"detail": "Internal server error."}
        assert response.headers["cache-control"] == "private, no-store"
    finally:
        event.remove(catalog_database, "before_cursor_execute", fail)


def test_single_read_benchmark_and_exact_large_totals(owned_product, catalog_database):
    client, _, factory, headers, workspace, key, subject = owned_product
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=i) for i in range(28)], units_sold=MAX_QUANTITY)
    durations, api_times = [], []
    def start(conn, cursor, sql, *args):
        assert sql.startswith("WITH owned_product")  # exactly the read query; no writes
        conn.info["forecast_started"] = perf_counter()
    def finish(conn, *args):
        durations.append((perf_counter() - conn.info.pop("forecast_started")) * 1000)
    event.listen(catalog_database, "before_cursor_execute", start)
    event.listen(catalog_database, "after_cursor_execute", finish)
    try:
        for _ in range(20):
            began = perf_counter()
            response = client.get(URL, headers=headers, params={"product_id": str(key), "forecast_origin": ORIGIN.isoformat()})
            api_times.append((perf_counter() - began) * 1000)
            assert response.json()["forecast"]["total_predicted_units"] == str(MAX_QUANTITY * 28)
    finally:
        event.remove(catalog_database, "before_cursor_execute", start)
        event.remove(catalog_database, "after_cursor_execute", finish)
    assert len(durations) == len(api_times)
    print(f"MA28 n=20 median query={median(durations):.3f}ms API={median(api_times):.3f}ms "
          f"body={len(response.content)}B process_peak={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.2f}MiB")


def test_challenger_policy_is_independent_of_readiness(owned_product, monkeypatch):
    client, _, factory, headers, workspace, key, subject = owned_product
    params = {"product_id": str(key), "forecast_origin": ORIGIN.isoformat()}

    def rejected(expected):
        response = client.get(URL, headers=headers, params=params | {"strategy": "lightgbm"})
        assert response.status_code == 200 and response.headers["cache-control"] == "private, no-store"
        result = response.json()
        assert result["status"] == "unavailable" and result["strategy_used"] is result["forecast"] is None
        assert result["requested_strategy"] == "lightgbm" and "research_only" in result["reason_codes"]
        assert result["model_id"] == "lightgbm_direct_final" and result["model_version"] == "m5-trial13-development-v1"
        assert result["readiness"] == readiness(client, headers, key)
        assert result["readiness"]["status"] == expected
        assert "predictions" not in response.text and "source_reference" not in response.text

    rejected("insufficient_data")
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=i) for i in range(28)], units_sold=3)
    monkeypatch.setenv("STOCKPILOT_M5_RESEARCH", "1")
    rejected("ready")
    default = forecast(client, headers, key)
    explicit = client.get(URL, headers=headers, params=params | {"strategy": "ma28"}).json()
    assert default.keys() == explicit.keys()
    assert default["forecast"] == explicit["forecast"]
    assert default["forecast"]["model_name"] == "MA(28)" and default["forecast"]["model_version"] == "1"
    assert default["forecast"]["average_daily_units"] == 3


def test_challenger_authorization_precedes_rejection(owned_product):
    client, auth, _, headers, workspace, key, _ = owned_product
    params = {"product_id": str(key), "strategy": "lightgbm"}
    for identity, changes, status in [
        ({}, {}, 401), (auth(), {}, 404), (headers, {"product_id": str(uuid4())}, 404),
        (headers, {"workspace_id": str(workspace)}, 422), (headers, {"strategy": "unknown"}, 422),
        (headers, {"strategy": ["lightgbm", "ma28"]}, 422),
        (headers, {"model_path": "arbitrary"}, 422), (headers, {"forecast_origin": "9999-12-31"}, 422),
    ]:
        result = client.get(URL, headers=identity, params=params | changes)
        assert result.status_code == status and result.headers["cache-control"] == "private, no-store"
        assert "readiness" not in result.text and "model_version" not in result.text


def test_snapshot_correction_between_reads_and_leap_day(owned_product, catalog_database):
    client, auth, factory, headers, workspace, key, subject = owned_product
    origin = date(2024, 2, 28)
    insert_days(factory, workspace, key, subject, [origin - timedelta(days=i) for i in range(28)])
    params = {"product_id": str(key), "forecast_origin": origin.isoformat(), "include_history": "true"}
    assert "history" not in forecast(client, headers, key, origin)
    assert client.get(URL, params=params, headers=auth()).status_code == 404
    for change in ({"include_history": "invalid"}, {"product_id": [str(key), str(key)]}):
        assert client.get(URL, params=params | change, headers=headers).status_code == 422

    def correct(_conn, _cursor, sql, *_):
        if sql.startswith("WITH owned_product"):
            insert_days(factory, workspace, key, subject, [origin], revision=2, previous_revision=1,
                        correction_reason="New report", units_sold=13)

    event.listen(catalog_database, "after_cursor_execute", correct)
    try:
        before = client.get(URL, params=params, headers=headers).json()
    finally:
        event.remove(catalog_database, "after_cursor_execute", correct)
    assert len(before["history"]) == 28 and before["history"][-1]["revision"] == 1
    assert sum(row["units_sold"] for row in before["history"]) == 0
    assert before["forecast"]["total_predicted_units"] == "0"
    # A separate sales read (the previous dashboard design) already sees revision two.
    later = client.get("/api/v1/sales", params={"product_id": str(key), "from_date": origin.isoformat()}, headers=headers)
    assert later.json()["items"][0]["units_sold"] == 13
    current = client.get(URL, params=params, headers=headers)
    assert current.headers["cache-control"] == "private, no-store"
    data = current.json()
    assert data["history"][-1] == {"business_date": "2024-02-28", "revision": 2, "units_sold": 13}
    assert data["forecast"]["total_predicted_units"] == "13"
    assert [p["target_date"] for p in data["forecast"]["predictions"]] == [
        (date(2024, 2, 29) + timedelta(days=i)).isoformat() for i in range(28)]
    assert all(p["predicted_units"] == 13 / 28 for p in data["forecast"]["predictions"])


def test_snapshot_and_readiness_benchmark(owned_product, catalog_database):
    client, _, factory, headers, workspace, key, subject = owned_product
    insert_days(factory, workspace, key, subject, [FIRST + timedelta(days=i) for i in range(28)], units_sold=MAX_QUANTITY)
    for endpoint, extra in [(URL + "/readiness", {}), (URL, {"include_history": "true"})]:
        sql_ms, http_ms = [], []

        def start(conn, cursor, statement, *args):
            assert statement.startswith("WITH owned_product")
            conn.info["started"] = perf_counter()

        def finish(conn, *args):
            sql_ms.append((perf_counter() - conn.info.pop("started")) * 1000)

        event.listen(catalog_database, "before_cursor_execute", start)
        event.listen(catalog_database, "after_cursor_execute", finish)
        try:
            for _ in range(20):
                began = perf_counter()
                response = client.get(endpoint, headers=headers, params={
                    "product_id": str(key), "forecast_origin": ORIGIN.isoformat(), **extra})
                http_ms.append((perf_counter() - began) * 1000)
                assert response.status_code == 200 and response.json()["status"] == "ready"
        finally:
            event.remove(catalog_database, "before_cursor_execute", start)
            event.remove(catalog_database, "after_cursor_execute", finish)
        assert len(sql_ms) == 20
        print(f"{endpoint} n=20 SQL={median(sql_ms):.3f}ms HTTP={median(http_ms):.3f}ms body={len(response.content)}B "
              f"peak={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.2f}MiB")
