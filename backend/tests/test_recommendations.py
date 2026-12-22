"""Independent periodic-review examples and isolated PostgreSQL request tests."""
import resource
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from statistics import median
from time import perf_counter
from uuid import uuid4

import pytest
from sqlalchemy import event, update

from app.forecast_engine import EngineFailure, Projection
from app.models import PurchaseOrderItem
from app.schemas.movements import MAX_QUANTITY
from app.schemas.replenishment import PolicyRead
from app.services import recommendations
from test_catalog_api import API, catalog_clients, catalog_database
from test_forecast_readiness import insert_days, owned_product
from test_planning_policy import call, setup_terms
from test_purchasing import ORDERS, SUPPLIERS, created, draft, receive
from test_stock_movements import opening

URL = API + "/replenishment/recommendations"


@pytest.mark.parametrize("daily,lead,review,buffer,stock,minimum,multiple,point,target,gap,quantity,extra", [
    (4, 3, 7, 5, 17, 2, 1, "17", "45", "28", 28, "0"),  # exact reorder point
    (4, 3, 7, 5, 21, 2, 6, "17", "45", "24", 24, "0"),  # above it, exact multiple
    (4, 3, 7, 5, 45, 20, 6, "17", "45", "0", 0, "0"),
    (0, 0, 1, 0, 0, 4, 6, "0", "0", "0", 0, "0"),
    (0, 0, 1, 3, 0, 10, 4, "3", "3", "3", 12, "9"),
    (Fraction(1, 28), 7, 14, 1, 1, 1, 3, "5/4", "7/4", "3/4", 3, "9/4"),
    (Fraction(29, 28), 0, 28, 0, 1, 10, 7, "0", "29", "28", 28, "0"),
    (Fraction(57, 28), 0, 1, 0, 0, 2, 2, "0", "57/28", "57/28", 4, "55/28"),
    (Fraction(MAX_QUANTITY * 28 - 1, 28), 0, 1, 0, MAX_QUANTITY - 1, 1, 1,
     "0", "252201579132747747/28", "27/28", 1, "1/28"),
])
def test_math(daily, lead, review, buffer, stock, minimum, multiple, point, target, gap, quantity, extra):
    now = datetime.now(UTC)
    policy = PolicyRead(supplier_id=uuid4(), base_unit="each", terms_updated_at=now, approved_at=now,
                        approved_by=uuid4(), revision=1, lead_time_days=lead, lead_time_basis="calendar_days",
                        review_days=review, safety_stock_units=buffer, minimum_order_quantity=minimum,
                        order_multiple=multiple, reservation_mode="owner_attests_no_reservations")
    calc, result = recommendations.calculate(now.date(), Fraction(daily), stock, policy, [])
    assert (calc.reorder_point, calc.order_up_to_target, calc.raw_gap, result, calc.extra_units) == (
        point, target, gap, quantity, extra)
    if minimum == 10 and buffer == 3:
        assert (calc.minimum_extra_units, calc.multiple_extra_units) == ("7", "2")
    if not quantity:
        assert calc.minimum_extra_units == calc.multiple_extra_units == "0"
    if stock == 17:
        assert not calc.below_reorder_point and (calc.lead_time_demand, calc.review_period_demand) == ("12", "28")


def prepare(owner, *, stock=5, daily=4, lead=2, **changes):
    client, _, factory, headers, workspace, key, subject = owner
    now = datetime.now(UTC)
    insert_days(factory, workspace, key, subject, [now.date() - timedelta(days=i) for i in range(1, 29)],
                verified_at=now, units_sold=daily)
    if stock is not None:
        created(opening(client, headers, key, stock))
    data = setup_terms(client, headers, key, lead) | changes
    assert call(client, headers, key, data).status_code == 200
    return data


def order_for(owner, data, offset, reference="order", quantity=10, submit=True):
    client, _, _, headers, _, key, _ = owner
    due = (datetime.now(UTC).date() + timedelta(days=offset)).isoformat() if offset is not None else None
    body = draft(data["supplier_id"], str(key), expected_delivery_date=due, reference=reference, quantity=quantity)
    order = created(client.post(ORDERS, headers=headers, json=body))
    if submit:
        assert client.post(f"{ORDERS}/{order['id']}/submit", headers=headers).status_code == 200
    return order


def read(owner):
    client, _, _, headers, _, key, _ = owner
    response = call(client, headers, key, path=URL)
    assert response.status_code == 200, response.text
    data = response.json()
    if data["blockers"]:
        assert data["status"] in ("blocked", "unavailable") and data["recommended_quantity"] is None
    return data


def test_access_and_missing_evidence(owned_product, signed):
    client, auth, _, headers, _, key, _ = owned_product
    for credentials, status in [({}, 401), ({"Authorization": "Bearer " + signed(wrong_key=True).credentials}, 401),
                                (auth(), 404)]:
        assert call(client, credentials, key, path=URL).status_code == status
    assert call(client, headers, uuid4(), path=URL).status_code == 404
    for suffix in ["", "?product_id=abc", f"?product_id={key}&product_id={key}", f"?product_id={key}&workspace_id=x",
                   f"?product_id={key}&forecast_origin=2025-02-01", f"?product_id={key}&strategy=lightgbm"]:
        resp = client.get(URL + suffix, headers=headers)
        assert resp.status_code == 422 and resp.headers["cache-control"] == "private, no-store"
    result = read(owned_product)
    assert {"unknown_stock", "policy_incomplete", "supplier_missing", "insufficient_sales_history"} <= set(result["blockers"])
    assert result["calculation"] is None
    setup_terms(client, headers, key)
    setup_terms(client, headers, key, 3, "Another")
    assert "supplier_choice_required" in read(owned_product)["blockers"]


def test_coverage_and_blockers(owned_product, monkeypatch):
    client, _, _, headers, _, key, _ = owned_product
    data = prepare(owned_product, lead=0, review_days=28, stock=None)
    assert read(owned_product)["blockers"] == ["unknown_stock"]
    created(opening(client, headers, key, 0))
    result = read(owned_product)
    assert result["readiness"]["suppliers"][0]["supplier_name"] == "Linked"
    assert result["recommended_quantity"] == 114 and result["calculation"]["raw_gap"] == "112"
    assert result["calculation"]["timing_warnings"] == []
    assert result["readiness"]["available_to_promise"] is None
    assert result["readiness"]["planning_stock_basis"] == "owner_attested_on_hand"
    with monkeypatch.context() as patch:
        original = Projection.targets
        patch.setattr(Projection, "targets", lambda self: list(original(self))[1:])
        assert read(owned_product)["blockers"] == ["forecast_horizon_insufficient"]
    with monkeypatch.context() as patch:
        def failed(*_):
            raise EngineFailure("invalid_predictions")
        patch.setattr(recommendations, "project_ma28", failed)
        assert read(owned_product)["status"] == "unavailable"
    for revision, (changes, reason) in enumerate([
        ({"review_days": 29}, "forecast_horizon_insufficient"),
        ({"lead_time_basis": "business_days"}, "business_calendar_unavailable"),
        ({"reservation_mode": "strict"}, "reservations_untracked"),
        ({"safety_stock_units": MAX_QUANTITY}, "order_quantity_limit"),
    ], 1):
        assert call(client, headers, key, data | changes | {"expected_revision": revision}).status_code == 200
        assert read(owned_product)["blockers"] == [reason]
    for invalid in [-1, 1.5, None, True]:
        assert call(client, headers, key, data | {"expected_revision": 5, "safety_stock_units": invalid}).status_code == 422


def test_zero_sales_and_stale_selection(owned_product):
    client, _, _, headers, _, key, _ = owned_product
    data = prepare(owned_product, stock=0, daily=0)
    setup_terms(client, headers, key, 0, "Faster")
    result = read(owned_product)
    assert result["status"] == "ready_no_order_needed" and result["recommended_quantity"] == 0
    path = f"{SUPPLIERS}/{data['supplier_id']}/products/{key}"
    assert client.patch(path, headers=headers, json={"minimum_order_quantity": 20}).status_code == 200
    assert "terms_changed" in read(owned_product)["blockers"]
    assert client.delete(path, headers=headers).status_code == 204
    assert "supplier_unlinked" in read(owned_product)["blockers"]


def test_day_boundaries_and_reconciliation(owned_product):
    client, _, factory, headers, _, key, _ = owned_product
    data = prepare(owned_product, stock=0)
    order_for(owned_product, data, 0, "draft", submit=False)
    late = order_for(owned_product, data, 9, "excluded", quantity=40)
    last = order_for(owned_product, data, 8, "last", quantity=36)
    result = read(owned_product)
    assert result["blockers"] == ["delivery_timing_gap"]
    calc = result["calculation"]
    assert calc["excluded_order_ids"] == [late["id"]] and calc["eligible_inbound"] == "36"
    assert calc["timing_warnings"] == ["shortfall_before_arrival", "shortfall_from_arrival_day"]
    order_for(owned_product, data, 0, "today", quantity=32)
    assert read(owned_product)["recommended_quantity"] == 0
    order_for(owned_product, data, None, "undated")
    order_for(owned_product, data, -1, "past")
    assert {"delivery_date_missing", "delivery_overdue"} <= set(read(owned_product)["blockers"])
    with factory.begin() as db:
        db.execute(update(PurchaseOrderItem).where(PurchaseOrderItem.order_id == last["id"])
                   .values(base_unit="case", received_quantity=1))
    assert {"unsupported_unit", "unavailable_supply_data"} <= set(read(owned_product)["blockers"])


def test_snapshot_across_commits(owned_product, catalog_database):
    client, _, factory, headers, workspace, key, subject = owned_product
    data = prepare(owned_product)
    order = order_for(owned_product, data, 1)
    line = order["items"][0]["id"]
    before = read(owned_product)
    assert before["calculation"]["raw_gap"] == "21" and before["recommended_quantity"] == 21

    def commit_during_read(write):
        previous = read(owned_product)
        ran = False

        def interleave(_conn, _cursor, sql, *_):
            nonlocal ran
            if not ran and "inventory_balances" in sql:
                ran = True
                write()

        event.listen(catalog_database, "after_cursor_execute", interleave)
        try:
            assert read(owned_product) == previous and ran
        finally:
            event.remove(catalog_database, "after_cursor_execute", interleave)
        return read(owned_product)

    token = uuid4()
    partial = commit_during_read(lambda: created(receive(client, headers, order, {line: 3}, token)))
    assert partial["calculation"]["eligible_inbound"] == "7" and partial["readiness"]["on_hand"] == 8
    created(receive(client, headers, order, {line: 3}, token))
    assert read(owned_product) == partial
    yesterday = datetime.now(UTC).date() - timedelta(days=1)
    revised = commit_during_read(lambda: insert_days(
        factory, workspace, key, subject, [yesterday], revision=2, previous_revision=1,
        correction_reason="Synthetic correction", verified_at=datetime.now(UTC), units_sold=5))
    assert revised["calculation"]["daily_expectation"] == "113/28" and revised["recommended_quantity"] == 24
    cancelled = commit_during_read(lambda: client.post(f"{ORDERS}/{order['id']}/cancel", headers=headers))
    assert cancelled["calculation"]["eligible_inbound"] == "0" and cancelled["recommended_quantity"] == 30
    changed = commit_during_read(lambda: call(client, headers, key, data | {"expected_revision": 1, "review_days": 1}))
    assert changed["policy"]["revision"] == 2 and changed["recommended_quantity"] == 6
    assert changed["calculation"]["timing_warnings"] == ["shortfall_before_arrival"]
    archived = commit_during_read(lambda: client.post(f"{SUPPLIERS}/{data['supplier_id']}/archive", headers=headers))
    assert archived["blockers"] == ["supplier_inactive"] and archived["readiness"]["policy_status"] == "stale"


def test_recommendation_performance_and_read_only(owned_product, catalog_database, monkeypatch):
    client, _, _, headers, _, key, _ = owned_product
    data = prepare(owned_product)
    statements, calculations = [], []
    original = recommendations.calculate

    def timed(*args):
        start = perf_counter()
        result = original(*args)
        calculations.append((perf_counter() - start) * 1_000_000)
        return result

    def trace(_conn, _cursor, sql, *_):
        statements.append(sql.split()[0])
        assert sql.startswith(("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY", "SELECT", "WITH"))

    monkeypatch.setattr(recommendations, "calculate", timed)
    existing = 0
    for lines in [0, 1, 50]:
        for i in range(existing, lines):
            order_for(owned_product, data, 0, f"bench-{i}", quantity=2)
        existing = lines
        times = []
        statements.clear()
        calculations.clear()
        event.listen(catalog_database, "before_cursor_execute", trace)
        try:
            for i in range(20):
                start = perf_counter()
                response = call(client, headers, key, path=URL)
                times.append((perf_counter() - start) * 1000)
                assert response.status_code == 200
                if i == 0:
                    body = response.content
                assert response.content == body
        finally:
            event.remove(catalog_database, "before_cursor_execute", trace)
        assert statements == ["SET", "SELECT", "WITH", "WITH", "SELECT", "SELECT"] * 20
        assert len(calculations) == 20 and len(response.json()["inbound_lines"]) == lines
        print(f"Recommendations lines={lines} n=20 statements=6 HTTP={median(times):.3f}ms "
              f"math={median(calculations):.2f}us body={len(body)}B "
              f"peak={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.2f}MiB")
