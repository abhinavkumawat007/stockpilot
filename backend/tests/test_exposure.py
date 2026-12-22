"""Hand-calculated coverage examples, plus owner-isolated database and transport checks."""
import resource
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction
from statistics import median
from time import perf_counter
from uuid import uuid4

import pytest
from sqlalchemy import event, update

from app.forecast_engine import Projection
from app.models import PurchaseOrderItem
from app.schemas.exposure import Scenario
from app.schemas.movements import MAX_QUANTITY
from app.schemas.replenishment import InboundLine, PolicyRead
from app.services import exposure
from test_catalog_api import API, catalog_clients, catalog_database
from test_forecast_readiness import insert_days, owned_product
from test_planning_policy import call, setup_terms
from test_purchasing import ORDERS, SUPPLIERS, created, receive
from test_recommendations import order_for, prepare

GET = API + "/replenishment/exposure"
POST = API + "/replenishment/simulations"
START = date(2024, 2, 28)


def today():
    return datetime.now(UTC).date()


def policy(lead=0, safety=0):
    now = datetime.now(UTC)
    return PolicyRead(supplier_id=uuid4(), base_unit="each", terms_updated_at=now, approved_at=now,
                      approved_by=uuid4(), revision=1, lead_time_days=lead, lead_time_basis="calendar_days",
                      review_days=7, safety_stock_units=safety, minimum_order_quantity=2,
                      order_multiple=3, reservation_mode="owner_attests_no_reservations")


def incoming(due, quantity):
    return InboundLine(order_id=uuid4(), supplier_id=uuid4(), base_unit="each", status="ordered",
                       ordered_quantity=quantity, received_quantity=0, cancelled_quantity=0,
                       outstanding_quantity=quantity, expected_delivery_date=due, delivery_status="scheduled")


@pytest.mark.parametrize("stock,daily,percent,safety,first_day,end,below,kind", [
    (0, 0, 0, 0, "0", "0", 0, "covered"),
    (0, 10, -100, 2, "0", "0", 28, "below_safety_stock"),
    (280, 10, 0, 0, "270", "0", 0, "covered"),
    (280, 10, 20, 0, "268", "-56", 5, "negative_coverage"),
    (280, 10, -20, 56, "272", "56", 0, "covered"),
    (280, 10, 100, 0, "260", "-280", 14, "negative_coverage"),
    (0, Fraction(1, 28), 25, 0, "-5/112", "-5/4", 28, "negative_coverage"),
    (30, 1, 0, 4, "29", "2", 2, "below_safety_stock"),
])
def test_exact_projection(stock, daily, percent, safety, first_day, end, below, kind):
    result = exposure.project(START, stock, Fraction(daily), policy(safety=safety), [],
                              Scenario(demand_change_percent=percent))
    assert len(result.days) == 28 and result.days[1].business_date == date(2024, 2, 29)
    assert result.days[-1].business_date == date(2024, 3, 26)
    assert (result.days[0].net_coverage, result.ending_net_coverage) == (first_day, end)
    assert (result.classification, result.days_below_safety_stock) == (kind, below)
    assert result.minimum_net_coverage == end
    if percent == 20:
        assert result.first_negative_date == date(2024, 3, 22)
        assert result.peak_cumulative_deficit == "56"
    if end == "0":
        assert result.first_negative_date is None and not result.days[-1].negative


def test_receipts_before_sales_and_conditional_recovery():
    start = date(2025, 12, 31)
    terms = policy()
    first = incoming(start, 5)
    last = incoming(start + timedelta(days=27), 200)
    outside = incoming(start + timedelta(days=28), 400)
    lines = [first, last, outside]
    baseline = exposure.project(start, 0, Fraction(5), terms, lines, Scenario())
    assert baseline.days[0].net_coverage == "0"
    assert baseline.first_negative_date == date(2026, 1, 1)
    assert baseline.minimum_net_coverage == "-130" and baseline.peak_cumulative_deficit == "130"
    assert baseline.ending_net_coverage == "65" and baseline.days[-1].conditional_after_deficit
    assert baseline.excluded_order_ids == [outside.order_id]
    case = Scenario(demand_change_percent=20, delay_order_id=last.order_id, delay_days=1,
                    order_quantity=3, supplier_id=terms.supplier_id, order_date=start, base_unit="each")
    adjusted = exposure.project(start, 0, Fraction(5), terms, lines, case)
    assert adjusted.hypothetical_arrival == start and adjusted.days[0].net_coverage == "2"
    assert adjusted.days[-1].cumulative_hypothetical_inbound == 3
    assert adjusted.days[-1].cumulative_confirmed_inbound == "5"
    assert adjusted.days[-1].cumulative_expected_sales == "168"
    assert adjusted.ending_net_coverage == "-160" and adjusted.excluded_order_ids == [last.order_id, outside.order_id]
    diff = exposure.compare(baseline, adjusted, case)
    assert (diff.ending_change, diff.deficit_change) == ("-225", "30")
    assert last.expected_delivery_date == date(2026, 1, 27)


def request(owner, scenarios=None, *, revision=1, status=200):
    client, _, _, headers, _, key, _ = owner
    if scenarios is None:
        response = client.get(GET, params={"product_id": str(key)}, headers=headers)
    else:
        response = client.post(POST, params={"product_id": str(key)}, headers=headers, json={
            "planning_date": today().isoformat(), "policy_revision": revision, "scenarios": scenarios,
        })
    assert response.status_code == status, response.text[:300]
    assert response.headers["cache-control"] == "private, no-store"
    return response


def order(data, quantity, day=0):
    return dict(order_date=(today() + timedelta(days=day)).isoformat(), order_quantity=quantity,
                base_unit="each", supplier_id=data["supplier_id"])


def test_combined_reset_and_arrival_boundaries(owned_product):
    data = prepare(owned_product)
    po = order_for(owned_product, data, 0, quantity=10)
    original = request(owned_product).json()
    assert original["evidence"]["recommended_quantity"] == 21
    assert original["baseline"]["ending_net_coverage"] == "-97"
    cases = [dict(**order(data, 21), delay_order_id=po["id"], delay_days=2, demand_change_percent=25),
             order(data, 3, 26), {}]
    result = request(owned_product, cases).json()
    assert result["baseline"] == original["baseline"] == result["comparisons"][2]["projection"]
    adjusted, outside, _ = result["comparisons"]
    assert adjusted["projection"]["days"][0]["net_coverage"] == "0"
    assert adjusted["projection"]["days"][1]["net_coverage"] == "-5"
    assert adjusted["projection"]["days"][2]["net_coverage"] == "21"
    assert adjusted["projection"]["ending_net_coverage"] == "-104" and adjusted["ending_change"] == "-7"
    assert outside["projection"]["hypothetical_outside_horizon"] and outside["ending_change"] == "0"
    assert request(owned_product).json() == original


def test_exact_target_check_and_timing_gap(owned_product, monkeypatch):
    data = prepare(owned_product, stock=0)
    order_for(owned_product, data, 8, quantity=36)
    result = request(owned_product).json()
    assert result["evidence"]["blockers"] == ["delivery_timing_gap"]
    assert result["status"] == "ready" and result["baseline"]["first_negative_date"] == today().isoformat()
    original = Projection.targets
    monkeypatch.setattr(Projection, "targets", lambda self: list(original(self))[:-1])
    result = request(owned_product).json()
    assert result["baseline"] is None and result["blockers"] == ["forecast_horizon_insufficient"]


def test_missing_or_inconsistent_evidence(owned_product):
    client, _, factory, headers, _, key, _ = owned_product
    empty = request(owned_product).json()
    assert empty["baseline"] is None and {"unknown_stock", "policy_incomplete", "insufficient_sales_history"} <= set(empty["blockers"])
    data = prepare(owned_product, reservation_mode="strict")
    assert request(owned_product, [{}]).json()["blockers"] == ["reservations_untracked"]
    assert call(client, headers, key, data | {"expected_revision": 1, "lead_time_basis": "business_days"}).status_code == 200
    assert "business_calendar_unavailable" in request(owned_product).json()["blockers"]
    po = order_for(owned_product, data, None)
    order_for(owned_product, data, -1, "past")
    assert {"delivery_date_missing", "delivery_overdue"} <= set(request(owned_product).json()["blockers"])
    with factory.begin() as db:
        db.execute(update(PurchaseOrderItem).where(PurchaseOrderItem.order_id == po["id"]).values(received_quantity=1))
    denied = request(owned_product).json()
    assert "unavailable_supply_data" in denied["blockers"] and denied["baseline"] is None
    path = f"{SUPPLIERS}/{data['supplier_id']}/products/{key}"
    assert client.patch(path, headers=headers, json={"lead_time_days": 10}).status_code == 200
    assert "terms_changed" in request(owned_product).json()["blockers"]


def test_security_and_bounds(owned_product, signed):
    client, auth, _, headers, _, key, _ = owned_product
    data = prepare(owned_product)
    for method, url in [("GET", GET), ("POST", POST)]:
        params = {"json": dict(policy_revision=1, planning_date=today().isoformat(), scenarios=[{}])} if method == "POST" else {}
        for credentials, expected in [({}, 401), ({"Authorization": "Bearer " + signed(wrong_key=True).credentials}, 401),
                                      (auth(), 404)]:
            r = client.request(method, url, headers=credentials, params={"product_id": str(key)}, **params)
            assert r.status_code == expected and r.headers["cache-control"] == "private, no-store"
        for query in ["", "?product_id=x", f"?product_id={key}&product_id={key}", f"?product_id={key}&workspace_id=a",
                      f"?product_id={key}&forecast_origin=2025-01-01", f"?product_id={key}&strategy=lightgbm"]:
            assert client.request(method, url + query, headers=headers, **params).status_code == 422
    for invalid in [order(data, x) for x in [0, 1, 4, -3, True, 3.5, MAX_QUANTITY + 1]] + [
        order(data, 3, -1), order(data, 3, 28), order(data, 3) | {"supplier_id": str(uuid4())},
        order(data, 3) | {"base_unit": "case"}, {"order_quantity": 3}, {"model": "other"},
        {"delay_order_id": str(uuid4()), "delay_days": 1}, {"delay_days": 1}, {"demand_change_percent": -101},
        {"demand_change_percent": 101}, {"demand_change_percent": 1.1}, {"demand_change_percent": False},
    ]:
        request(owned_product, [invalid], status=422)
    request(owned_product, [{}], revision=0, status=422)
    request(owned_product, [{}], revision=2, status=409)
    request(owned_product, [], status=422)
    request(owned_product, [{}] * 4, status=422)
    for raw, status in [('{"policy_revision":1,"planning_date":"' + today().isoformat()
                         + '","scenarios":[{"demand_change_percent":NaN}]}', 422), ("{", 422), (" " * 8193, 413)]:
        assert client.post(POST, headers=headers | {"Content-Type": "application/json"},
                           params={"product_id": str(key)}, content=raw).status_code == status


def test_simulation_snapshot_during_commits(owned_product, catalog_database):
    client, _, factory, headers, workspace, key, subject = owned_product
    data = prepare(owned_product)
    po = order_for(owned_product, data, 1)
    cases = [{}, {"demand_change_percent": 50}, order(data, 3)]

    def interleave(write, revision=1, next_revision=1):
        before = request(owned_product, cases, revision=revision).json()
        ran = False

        def after_balance(_conn, _cursor, sql, *_):
            nonlocal ran
            if not ran and "inventory_balances" in sql:
                ran = True
                write()

        event.listen(catalog_database, "after_cursor_execute", after_balance)
        try:
            assert request(owned_product, cases, revision=revision).json() == before and ran
        finally:
            event.remove(catalog_database, "after_cursor_execute", after_balance)
        return request(owned_product, cases, revision=next_revision).json()

    partial = interleave(lambda: created(receive(client, headers, po, {po["items"][0]["id"]: 3})))
    assert partial["baseline"]["days"][0]["net_coverage"] == "4"
    assert partial["baseline"]["days"][1]["confirmed_inbound"] == "7"
    corrected = interleave(lambda: insert_days(
        factory, workspace, key, subject, [today() - timedelta(days=1)], revision=2, previous_revision=1,
        correction_reason="Synthetic correction", verified_at=datetime.now(UTC), units_sold=32))
    assert corrected["baseline"]["ending_net_coverage"] == "-125"
    assert corrected["comparisons"][1]["projection"]["ending_net_coverage"] == "-195"
    cancelled = interleave(lambda: client.post(f"{ORDERS}/{po['id']}/cancel", headers=headers))
    assert cancelled["baseline"]["ending_net_coverage"] == "-132"
    updated = interleave(lambda: call(client, headers, key, data | {"expected_revision": 1, "safety_stock_units": 7}),
                         next_revision=2)
    assert updated["baseline"]["days"][0]["below_safety_stock"]
    archived = interleave(lambda: client.post(f"{SUPPLIERS}/{data['supplier_id']}/archive", headers=headers), 2, 2)
    assert archived["blockers"] == ["supplier_inactive"] and archived["comparisons"] == []


def test_exposure_performance(owned_product, catalog_database, monkeypatch):
    data = prepare(owned_product)
    sql_calls, pure = [], []
    original = exposure.project

    def measure(*args):
        start = perf_counter()
        result = original(*args)
        pure.append((perf_counter() - start) * 1e6)
        return result

    def trace(_conn, _cursor, sql, *_):
        assert sql.startswith(("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY", "SELECT", "WITH"))
        sql_calls.append(sql.split()[0])

    monkeypatch.setattr(exposure, "project", measure)
    count = 0
    for lines in (1, 50):
        for i in range(count, lines):
            po = order_for(owned_product, data, i % 28, f"sample-{i}", 2)
        count = lines
        combined = dict(**order(data, 6), delay_order_id=po["id"], delay_days=4, demand_change_percent=20)
        for cases in (None, [combined], [combined, {"demand_change_percent": -20}, order(data, 12)]):
            scenarios = len(cases or [])
            times = []
            pure.clear()
            sql_calls.clear()
            event.listen(catalog_database, "before_cursor_execute", trace)
            try:
                for i in range(20):
                    start = perf_counter()
                    response = request(owned_product, cases)
                    times.append((perf_counter() - start) * 1000)
                    if i == 0:
                        body = response.content
                    assert response.content == body
            finally:
                event.remove(catalog_database, "before_cursor_execute", trace)
            assert sql_calls == ["SET", "SELECT", "WITH", "WITH", "SELECT", "SELECT"] * 20
            assert len(pure) == 20 * (1 + scenarios)
            print(f"Exposure lines={lines} scenarios={scenarios} n=20 SQL=6 HTTP={median(times):.3f}ms "
                  f"projection={median(pure):.1f}us bytes={len(body)} peak={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.2f}MiB")
