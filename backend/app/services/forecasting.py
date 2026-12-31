"""Evaluate effective customer-sales history and generate on-demand MA(28) forecasts."""

from collections import Counter
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, select, true
from sqlalchemy.orm import Session

from app.forecast_engine import ForecastEngine, MovingAverage, Projection, SalesWindow
from app.models import DailySalesObservation, Product, Workspace
from app.schemas.forecasting import (ChallengerUnavailable, DailyPrediction, ForecastReadiness, ForecastResponse,
                                     ForecastSnapshot, HistoricalSale, HISTORY_DAYS, MovingAverageForecast, ReasonCode, Strategy)
from app.schemas.movements import MAX_QUANTITY


VERIFIED_SOURCES = frozenset({"customer_sales_report", "customer_sales_events"})


def completed_origin(requested: date | None, now: datetime) -> date:
    """UTC is the sole business-date policy until a workspace timezone exists."""
    last_closed = now.astimezone(UTC).date() - timedelta(days=1)
    origin = requested if requested is not None else last_closed
    if origin > last_closed or origin < date.min + timedelta(days=HISTORY_DAYS - 1):
        raise HTTPException(422, "Forecast origin must be a completed UTC business date.")
    return origin


def observation_reason(row: DailySalesObservation, base_unit: str, now: datetime) -> ReasonCode | None:
    quantity = row.units_sold
    if (
        row.business_timezone != "UTC"
        or (quantity is not None and (type(quantity) is not int or not 0 <= quantity <= MAX_QUANTITY))
        or row.coverage_status not in {"complete", "partial", "unknown"}
        or (row.coverage_status == "complete" and quantity is None)
        or (row.coverage_status == "unknown" and quantity is not None)
    ):
        return "invalid_observation"
    if row.coverage_status != "complete":
        return "incomplete_coverage"
    if (
        row.source_kind not in VERIFIED_SOURCES
        or not row.source_reference
        or not row.source_reference.strip()
        or row.verified_at is None
        or row.verified_by_subject is None
        or row.verified_at.utcoffset() is None
        or not row.business_date < row.verified_at.astimezone(UTC).date()
        or row.verified_at > now
    ):
        return "unverified_provenance"
    if row.base_unit != base_unit:
        return "unit_mismatch"
    return None


def evaluate_readiness(
    product_id: UUID, base_unit: str, origin: date, observations: Sequence[DailySalesObservation], now: datetime,
) -> ForecastReadiness:
    """Count distinct verified, complete business dates in the exact trailing window."""
    first = origin - timedelta(days=HISTORY_DAYS - 1)
    by_date = {row.business_date: row for row in observations}
    if len(by_date) != len(observations) or any(not first <= day <= origin for day in by_date):
        # A repository contract violation must never be mistaken for complete coverage.
        raise ValueError("Daily sales observations must be canonical, unique and within the readiness window.")
    counts: Counter[ReasonCode] = Counter()
    verified: list[date] = []
    attested = 0
    for row in observations:
        reason = observation_reason(row, base_unit, now)
        if reason is None:
            verified.append(row.business_date)
            if row.attestation_method == "user_attested":
                attested += 1
        else:
            counts[reason] += 1
    missing = HISTORY_DAYS - len(by_date)
    reasons: list[ReasonCode] = []
    if not observations:
        reasons.append("sales_history_unavailable")
    elif missing:
        reasons.append("missing_dates")
    for code in ("incomplete_coverage", "unverified_provenance", "unit_mismatch", "invalid_observation"):
        if counts[code]:
            reasons.append(code)
    ready = len(verified) == HISTORY_DAYS
    return ForecastReadiness(
        product_id=product_id, forecast_origin=origin,
        status="ready" if ready else "insufficient_data",
        verified_days=len(verified), user_attested_days=attested, recorded_verification_days=len(verified) - attested,
        missing_days=missing,
        incomplete_days=counts["incomplete_coverage"], unverified_days=counts["unverified_provenance"],
        unit_mismatch_days=counts["unit_mismatch"], invalid_days=counts["invalid_observation"],
        coverage_start=min(verified, default=None), coverage_end=max(verified, default=None),
        reason_codes=reasons,
        next_action="none" if ready else "resolve_sales_observations" if counts else "import_verified_sales",
    )


def read_window(db: Session, subject: UUID, product_id: UUID, origin: date) -> tuple[str, list[DailySalesObservation]]:
    """One PostgreSQL statement snapshot covers ownership, base unit and effective revisions."""
    product = (select(Product.id, Product.workspace_id, Product.base_unit)
               .join(Workspace, Workspace.id == Product.workspace_id)
               .where(Workspace.owner_subject == subject, Product.id == product_id, Product.in_catalog()).cte("owned_product"))
    row = DailySalesObservation
    scope = and_(row.product_id == product.c.id, row.workspace_id == product.c.workspace_id)
    latest = (select(row.business_date, func.max(row.revision).label("revision"))
              .join(product, scope)
              .where(row.business_date.between(origin - timedelta(days=HISTORY_DAYS - 1), origin))
              .group_by(row.business_date).subquery())
    records = db.execute(select(product.c.base_unit, row).select_from(product)
                         .outerjoin(latest, true())
                         .outerjoin(row, and_(scope, row.business_date == latest.c.business_date,
                                              row.revision == latest.c.revision))
                         .order_by(latest.c.business_date)).all()
    if not records:
        raise HTTPException(404, "Product not found.")
    return records[0][0], [observation for _, observation in records if observation is not None]


def get_readiness(db: Session, subject: UUID, product_id: UUID, requested_origin: date | None) -> ForecastReadiness:
    origin = completed_origin(requested_origin, datetime.now(UTC))
    unit, history = read_window(db, subject, product_id, origin)
    return evaluate_readiness(product_id, unit, origin, history, datetime.now(UTC))


CHAMPION: ForecastEngine[SalesWindow] = MovingAverage()


def project_ma28(origin: date, history: Sequence[DailySalesObservation]) -> tuple[SalesWindow, Projection]:
    """Project an already eligible window and retain its exact numerator for downstream arithmetic."""
    window = SalesWindow(origin, tuple(row.units_sold for row in history))
    return window, CHAMPION.predict(window)


def get_forecast(db: Session, subject: UUID, product_id: UUID, requested_origin: date | None,
                 strategy: Strategy = "ma28", *, include_history: bool = False) -> ForecastSnapshot | ForecastResponse | ChallengerUnavailable:
    origin = completed_origin(requested_origin, datetime.now(UTC))
    unit, history = read_window(db, subject, product_id, origin)
    generated_at = datetime.now(UTC)
    readiness = evaluate_readiness(product_id, unit, origin, history, generated_at)
    # The customer process has no research adapter, even in a test environment.
    if strategy == "lightgbm":
        return ChallengerUnavailable(readiness=readiness)
    if strategy != "ma28":
        raise HTTPException(422, "Invalid request.")
    forecast = None
    if readiness.status == "ready":
        window, projection = project_ma28(origin, history)
        # Exact numerator also equals the 28-day total. Avoid summing rounded floats.
        forecast = MovingAverageForecast(
            historical_units_sold=str(window.total), average_daily_units=projection.units[0],
            total_predicted_units=str(window.total), model_version=projection.model.version,
            predictions=[DailyPrediction(target_date=day, horizon_step=step, predicted_units=value, base_unit=unit)
                         for day, step, value in projection.targets()],
        )
    response = ForecastResponse(**readiness.model_dump(), generated_at=generated_at,
                            historical_observation_count=len(history),
                            source_day_counts=Counter(row.source_kind for row in history), forecast=forecast)
    if not include_history:
        return response
    # Only expose the effective inputs already used by the successful calculation.
    inputs = [HistoricalSale(business_date=row.business_date, units_sold=row.units_sold, revision=row.revision)
              for row in history] if forecast is not None else []
    return ForecastSnapshot(**response.model_dump(), history=inputs)
