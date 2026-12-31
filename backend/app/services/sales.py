"""Record and read immutable customer daily-sales revisions."""

import hashlib
import json
from datetime import UTC, date, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import DailySalesObservation, Product
from app.schemas.catalog import Page
from app.schemas.sales import ManualSale, SaleCorrection, SalesEntry, SalesListParams, SalesRead, SalesValues
from app.services.catalog import lock_product
from app.services.forecasting import completed_origin


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def scoped_product(db: Session, workspace: UUID, product_id: UUID) -> Product:
    result = db.scalar(select(Product).where(Product.workspace_id == workspace, Product.id == product_id, Product.in_catalog()))
    if result is None:
        raise HTTPException(404, "Product not found.")
    return result


def effective_query(workspace: UUID, *filters):
    """Return the current revision for each scoped product/day, including revoked coverage."""
    row = DailySalesObservation
    scope = (row.workspace_id == workspace, *filters)
    latest = (select(row.product_id, row.business_date, func.max(row.revision).label("revision"))
              .where(*scope).group_by(row.product_id, row.business_date).subquery())
    return (select(row).join(latest, and_(row.product_id == latest.c.product_id,
                                         row.business_date == latest.c.business_date, row.revision == latest.c.revision))
            .where(*scope))


def effective_for_pairs(db: Session, workspace: UUID, pairs: set[tuple[UUID, date]]):
    if not pairs:
        return {}
    rows = db.scalars(effective_query(workspace, tuple_(DailySalesObservation.product_id,
                                                       DailySalesObservation.business_date).in_(sorted(pairs)))).all()
    return {(row.product_id, row.business_date): row for row in rows}


def by_key(db: Session, workspace: UUID, key: UUID):
    return db.scalar(select(DailySalesObservation).where(
        DailySalesObservation.workspace_id == workspace, DailySalesObservation.idempotency_key == key))


def read_sale(row: DailySalesObservation, product: Product) -> SalesRead:
    provenance = ("user_attested" if row.attestation_method == "user_attested"
                  else "recorded_verification" if row.verified_at is not None else "unverified")
    return SalesRead(
        product_id=row.product_id, product_name=product.name, sku=product.sku, business_date=row.business_date,
        business_timezone=row.business_timezone, revision=row.revision, previous_revision=row.previous_revision,
        base_unit=row.base_unit, units_sold=row.units_sold, coverage_status=row.coverage_status,
        source_kind=row.source_kind, source_reference=row.source_reference, reported_source_reference=row.reported_source_reference,
        provenance=provenance, ingestion_method=row.ingestion_method, recorded_by_subject=row.recorded_by_subject,
        verified_by_subject=row.verified_by_subject, verified_at=row.verified_at, created_at=row.created_at,
        correction_reason=row.correction_reason, import_id=row.import_id, import_row=row.import_row,
    )


def matches_entry(row: DailySalesObservation, entry: SalesValues) -> bool:
    # Legacy records have no known attestation or submitted reference contract.
    return (row.ingestion_method is not None and row.base_unit == entry.base_unit
            and row.units_sold == entry.units_sold and row.coverage_status == entry.coverage_status
            and row.source_kind == entry.source_kind and row.reported_source_reference == entry.source_reference
            and (row.attestation_method == "user_attested") == entry.attested)


def new_observation(workspace: UUID, subject: UUID, entry: SalesEntry, key: UUID, request_hash: str, *,
                    previous: DailySalesObservation | None = None, reason: str | None = None,
                    import_id: UUID | None = None, import_row: int | None = None):
    verified_at = datetime.now(UTC) if entry.attested else None
    source = f"csv:{import_id}:{import_row}" if import_id is not None else f"manual:{key}"
    return DailySalesObservation(
        workspace_id=workspace, product_id=entry.product_id, business_date=entry.business_date,
        revision=previous.revision + 1 if previous else 1, previous_revision=previous.revision if previous else None,
        base_unit=entry.base_unit, units_sold=entry.units_sold, coverage_status=entry.coverage_status,
        source_kind=entry.source_kind, source_reference=source, verified_by_subject=subject if entry.attested else None,
        verified_at=verified_at, idempotency_key=key, request_hash=request_hash, correction_reason=reason,
        ingestion_method="csv" if import_id is not None else "manual", recorded_by_subject=subject,
        reported_source_reference=entry.source_reference, attestation_method="user_attested" if entry.attested else None,
        import_id=import_id, import_row=import_row,
    )


def record_sale(db: Session, workspace: UUID, subject: UUID, entry: SalesEntry, key: UUID, *,
                expected_revision: int | None = None, reason: str | None = None) -> SalesRead:
    request_hash = digest({"entry": entry.model_dump(mode="json"), "expected_revision": expected_revision,
                           "correction_reason": reason})

    def replay(product, existing):
        if existing.request_hash != request_hash:
            raise HTTPException(409, "This sales key was already used for a different observation.")
        return read_sale(existing, product)

    try:
        product = lock_product(db, workspace, entry.product_id)
        existing = by_key(db, workspace, key)
        if existing is not None:
            result = replay(product, existing)
            db.commit()
            return result
        completed_origin(entry.business_date, datetime.now(UTC))
        if product.base_unit != entry.base_unit:
            raise HTTPException(409, "The product base unit changed. Reopen the sales form.")
        latest = effective_for_pairs(db, workspace, {(entry.product_id, entry.business_date)}).get(
            (entry.product_id, entry.business_date))
        if expected_revision is None and latest is not None:
            raise HTTPException(409, "Sales already exist for this date. Submit a correction.")
        if expected_revision is not None and (latest is None or latest.revision != expected_revision):
            raise HTTPException(409, "Sales history changed. Reopen the correction.")
        row = new_observation(workspace, subject, entry, key, request_hash, previous=latest, reason=reason)
        db.add(row)
        db.flush()
        result = read_sale(row, product)
        db.commit()
        return result
    except IntegrityError as exc:
        db.rollback()
        # Different products can race for the same workspace idempotency key.
        existing = by_key(db, workspace, key)
        if existing is not None:
            return replay(scoped_product(db, workspace, entry.product_id), existing)
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint == "daily_sales_observations_pkey":
            raise HTTPException(409, "Sales history changed. Reopen the correction.") from None
        raise
    except Exception:
        db.rollback()
        raise


def manual_sale(db: Session, workspace: UUID, subject: UUID, data: ManualSale) -> SalesRead:
    return record_sale(db, workspace, subject, SalesEntry.model_validate(data.model_dump(exclude={"idempotency_key"})),
                       data.idempotency_key)


def correct_sale(db: Session, workspace: UUID, subject: UUID, product_id: UUID, day: date,
                 data: SaleCorrection) -> SalesRead:
    entry = SalesEntry(product_id=product_id, business_date=day,
                       **data.model_dump(exclude={"idempotency_key", "expected_revision", "correction_reason"}))
    return record_sale(db, workspace, subject, entry, data.idempotency_key,
                       expected_revision=data.expected_revision, reason=data.correction_reason)


def list_sales(db: Session, workspace: UUID, params: SalesListParams) -> Page[SalesRead]:
    row = DailySalesObservation
    filters = []
    if params.product_id is not None:
        scoped_product(db, workspace, params.product_id)
        filters.append(row.product_id == params.product_id)
    if params.from_date is not None:
        filters.append(row.business_date >= params.from_date)
    if params.to_date is not None:
        filters.append(row.business_date <= params.to_date)
    query = effective_query(workspace, *filters).add_columns(Product).join(
        Product, and_(Product.workspace_id == row.workspace_id, Product.id == row.product_id)).where(Product.in_catalog())
    if params.q:
        query = query.where(or_(Product.name.icontains(params.q, autoescape=True), Product.sku.icontains(params.q, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    records = db.execute(query.order_by(row.business_date.desc(), row.product_id)
                         .offset(params.offset).limit(params.page_size)).all()
    return Page[SalesRead](items=[read_sale(sale, product) for sale, product in records],
                           total=total or 0, page=params.page, page_size=params.page_size)


def revision_history(db: Session, workspace: UUID, product_id: UUID, day: date, params) -> Page[SalesRead]:
    product = scoped_product(db, workspace, product_id)
    row = DailySalesObservation
    query = select(row).where(row.workspace_id == workspace, row.product_id == product_id, row.business_date == day)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    records = db.scalars(query.order_by(row.revision.desc()).offset(params.offset).limit(params.page_size)).all()
    return Page[SalesRead](items=[read_sale(sale, product) for sale in records], total=total or 0,
                           page=params.page, page_size=params.page_size)
