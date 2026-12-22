"""Periodic review from one owner-scoped snapshot. No writes or purchasing actions."""
from collections.abc import Sequence
from datetime import date, timedelta
from fractions import Fraction
from math import ceil
from uuid import UUID

from sqlalchemy.orm import Session

from app.forecast_engine import MA28, EngineFailure
from app.schemas.movements import MAX_QUANTITY
from app.schemas.replenishment import (
    Calculation, InboundLine, PolicyRead, Recommendation, RecommendationBlocker, TimingWarning,
)
from app.services.forecasting import project_ma28
from app.services.replenishment import collect_evidence


def calculate(today: date, daily: Fraction, stock: int, policy: PolicyRead,
              lines: Sequence[InboundLine]) -> tuple[Calculation, int]:
    """Inputs have passed readiness and reconciliation. Day zero is the review date."""
    lead = policy.lead_time_days
    horizon = lead + policy.review_days
    arrivals = [0] * horizon
    excluded = []
    for line in lines:
        if line.expected_delivery_date is None or line.expected_delivery_date < today:
            raise ValueError("Expected a current dated supply schedule.")
        offset = (line.expected_delivery_date - today).days
        if offset < horizon:
            arrivals[offset] += line.outstanding_quantity
        else:
            excluded.append(line.order_id)

    point = daily * lead + policy.safety_stock_units
    target = point + daily * policy.review_days
    inbound = sum(arrivals)
    gap = max(Fraction(0), target - stock - inbound)
    multiple = policy.order_multiple
    required = max(gap, Fraction(policy.minimum_order_quantity)) if gap else Fraction(0)
    quantity = multiple * ceil(required / multiple)

    # A sufficient ending balance cannot retroactively cover earlier sales.
    supply = stock
    warnings: list[TimingWarning] = []
    for offset, arrival in enumerate(arrivals):
        supply += arrival
        if offset == lead:
            supply += quantity
        if supply < daily * (offset + 1):
            warning = "shortfall_before_arrival" if offset < lead else "shortfall_from_arrival_day"
            if warning not in warnings:
                warnings.append(warning)

    return Calculation(
        daily_expectation=str(daily), lead_time_demand=str(daily * lead),
        review_period_demand=str(daily * policy.review_days), planning_stock=stock,
        reorder_point=str(point), below_reorder_point=stock < point, order_up_to_target=str(target),
        eligible_inbound=str(inbound), excluded_order_ids=excluded, raw_gap=str(gap),
        minimum_extra_units=str(required - gap), multiple_extra_units=str(quantity - required),
        extra_units=str(quantity - gap), timing_warnings=warnings,
        explanation=(
            "Review today using physical stock under the owner's no-reservations declaration. "
            "Cover lead and review days plus fixed safety stock, less stock and scheduled arrivals "
            "before the next cycle. Round a positive gap up to the smallest multiple meeting the minimum. "
            "Deliveries precede that day's sales by assumption. Coverage of earlier demand is not guaranteed."
        ),
    ), quantity


def get_recommendation(db: Session, subject: UUID, product_id: UUID, *,
                       full_horizon: bool = False) -> Recommendation:
    evidence = collect_evidence(db, subject, product_id)
    assessment, policy = evidence.readiness, evidence.policy
    today = assessment.business_date_utc
    forecast = assessment.forecast_readiness
    blockers: list[RecommendationBlocker] = list(assessment.reason_codes)
    days = None
    if policy and policy.lead_time_basis == "calendar_days":
        days = policy.lead_time_days + policy.review_days
        if days > forecast.forecast_horizon_days:
            blockers.append("forecast_horizon_insufficient")
    result = Recommendation(
        readiness=assessment, policy=policy, inbound_lines=evidence.schedule.lines,
        protection_days=days, model_version=MA28.version, status="blocked", blockers=blockers,
        calculation=None, recommended_quantity=None,
    )
    if blockers:
        return result
    assert policy and days and assessment.on_hand is not None and assessment.planning_stock_basis
    try:
        window, projection = project_ma28(forecast.forecast_origin, evidence.history)
    except EngineFailure:
        result.status = "unavailable"
        result.blockers.append("forecast_unavailable")
        return result
    targets = list(projection.targets())
    required = forecast.forecast_horizon_days if full_horizon else days
    if (projection.model != MA28 or projection.origin != today - timedelta(days=1)
            or len(targets) < required or any(day != today + timedelta(days=i)
                                         for i, (day, _, _) in enumerate(targets[:required]))):
        result.blockers.append("forecast_horizon_insufficient")
        return result

    # Use the same exact total as the forecast API, never its rounded daily JSON float.
    daily = Fraction(window.total, len(window.quantities))
    if any(value != float(daily) for _, _, value in targets):
        result.status = "unavailable"
        result.blockers.append("forecast_unavailable")
        return result
    calc, quantity = calculate(today, daily, assessment.on_hand, policy, result.inbound_lines)
    result.calculation = calc
    if quantity > MAX_QUANTITY:
        result.blockers.append("order_quantity_limit")
    elif not quantity and calc.timing_warnings:
        result.blockers.append("delivery_timing_gap")
    else:
        result.status = "ready_with_recommendation" if quantity else "ready_no_order_needed"
        result.recommended_quantity = quantity
    if result.blockers:
        calc.minimum_extra_units = calc.multiple_extra_units = calc.extra_units = None
    return result
