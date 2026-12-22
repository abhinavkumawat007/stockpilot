"""Deterministic end-of-day coverage. Only the evidence read touches PostgreSQL."""
from datetime import date, timedelta
from fractions import Fraction
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.schemas.exposure import Comparison, Coverage, CoverageDay, Exposure, Scenario, SimulationRequest
from app.schemas.forecasting import FORECAST_HORIZON_DAYS as HORIZON
from app.schemas.replenishment import InboundLine, PolicyRead
from app.services.planning_policy import calendar_delivery_date
from app.services.recommendations import get_recommendation


def project(today: date, stock: int, daily: Fraction, policy: PolicyRead,
            lines: list[InboundLine], scenario: Scenario) -> Coverage:
    """Project one independently validated alternative, without editing its source evidence."""
    demand = daily * Fraction(100 + scenario.demand_change_percent, 100)
    end = today + timedelta(days=HORIZON)
    arrivals = [0] * HORIZON
    excluded = []
    delayed = None
    for line in lines:
        due = line.expected_delivery_date
        if due is None or due < today:
            raise ValueError("Supply needs a current delivery date.")
        if line.order_id == scenario.delay_order_id:
            due += timedelta(days=scenario.delay_days)
            delayed = due
        if due < end:
            arrivals[(due - today).days] += line.outstanding_quantity
        else:
            excluded.append(line.order_id)
    arrival = (calendar_delivery_date(scenario.order_date, policy.lead_time_days)
               if scenario.order_date else None)
    days = []
    first = minimum = None
    confirmed = hypothetical = below = 0
    for offset, incoming in enumerate(arrivals):
        day = today + timedelta(days=offset)
        extra = scenario.order_quantity if arrival == day else 0
        confirmed += incoming
        hypothetical += extra
        sales = demand * (offset + 1)
        net = stock + confirmed + hypothetical - sales
        below += net < policy.safety_stock_units
        days.append(CoverageDay(
            business_date=day, expected_sales=str(demand), cumulative_expected_sales=str(sales),
            confirmed_inbound=str(incoming), cumulative_confirmed_inbound=str(confirmed),
            hypothetical_inbound=extra, cumulative_hypothetical_inbound=hypothetical,
            net_coverage=str(net), safety_stock_units=policy.safety_stock_units,
            negative=net < 0, below_safety_stock=net < policy.safety_stock_units,
            conditional_after_deficit=first is not None,
        ))
        if first is None and net < 0:
            first = day
        minimum = net if minimum is None else min(minimum, net)
    return Coverage(
        classification="negative_coverage" if first else "below_safety_stock" if below else "covered",
        days=days, first_negative_date=first, minimum_net_coverage=str(minimum),
        peak_cumulative_deficit=str(max(0, -minimum)), days_below_safety_stock=below,
        ending_net_coverage=days[-1].net_coverage, excluded_order_ids=excluded,
        delayed_delivery_date=delayed, hypothetical_arrival=arrival,
        hypothetical_outside_horizon=arrival is not None and arrival >= end,
    )


def compare(baseline: Coverage, adjusted: Coverage, scenario: Scenario) -> Comparison:
    return Comparison(
        inputs=scenario, projection=adjusted,
        minimum_change=str(Fraction(adjusted.minimum_net_coverage) - Fraction(baseline.minimum_net_coverage)),
        deficit_change=str(Fraction(adjusted.peak_cumulative_deficit) - Fraction(baseline.peak_cumulative_deficit)),
        ending_change=str(Fraction(adjusted.ending_net_coverage) - Fraction(baseline.ending_net_coverage)),
        below_threshold_days_change=adjusted.days_below_safety_stock - baseline.days_below_safety_stock,
    )


def validate_scenario(scenario: Scenario, policy: PolicyRead, today: date, lines: list[InboundLine]) -> None:
    if scenario.delay_order_id:
        line = next((item for item in lines if item.order_id == scenario.delay_order_id), None)
        if line is None or line.expected_delivery_date is None or line.expected_delivery_date >= today + timedelta(days=HORIZON):
            raise HTTPException(422, "Choose a scheduled delivery in the forecast window.")
    if scenario.order_quantity is not None:
        if (scenario.supplier_id != policy.supplier_id or scenario.base_unit != policy.base_unit
                or scenario.order_quantity < policy.minimum_order_quantity
                or scenario.order_quantity % policy.order_multiple
                or not today <= scenario.order_date < today + timedelta(days=HORIZON)):
            raise HTTPException(422, "Check the hypothetical order against the approved terms.")


def get_exposure(db: Session, subject: UUID, product_id: UUID, request: SimulationRequest | None = None) -> Exposure:
    evidence = get_recommendation(db, subject, product_id, full_horizon=True)
    today = evidence.readiness.business_date_utc
    policy = evidence.policy
    if request and (request.planning_date != today or (policy and request.policy_revision != policy.revision)):
        raise HTTPException(409, "Planning evidence changed. Refresh the baseline.")
    # Order-only blockers (e.g. an early timing gap) are precisely what coverage can illustrate.
    if evidence.calculation is None or policy is None:
        return Exposure(status="unavailable" if evidence.status == "unavailable" else "blocked",
                        evidence=evidence, blockers=evidence.blockers, baseline=None, comparisons=[])
    scenarios = request.scenarios if request else []
    for scenario in scenarios:
        validate_scenario(scenario, policy, today, evidence.inbound_lines)
    calc = evidence.calculation
    args = (today, calc.planning_stock, Fraction(calc.daily_expectation), policy, evidence.inbound_lines)
    baseline = project(*args, Scenario())
    return Exposure(status="ready", evidence=evidence, blockers=[], baseline=baseline,
                    comparisons=[compare(baseline, project(*args, case), case) for case in scenarios])
