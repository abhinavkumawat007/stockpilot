"""Bounded CSV validation, replay-safe preview and atomic accepted imports."""

import csv
import hashlib
import io
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID, uuid5

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Product, SalesImport
from app.schemas.sales import CSV_COLUMNS, MAX_CSV_BYTES, MAX_CSV_ROWS, CsvCommit, CsvUpload, ImportPreview, ImportRead, PreviewRow, SalesEntry
from app.services.forecasting import completed_origin
from app.services.sales import digest, effective_for_pairs, matches_entry, new_observation


@dataclass(frozen=True)
class ParsedRow:
    number: int
    product_id: UUID | None
    day: date | None
    entry: SalesEntry | None
    issue: str | None


def parse_row(number: int, fields: list[str], now: datetime) -> ParsedRow:
    if len(fields) != len(CSV_COLUMNS):
        return ParsedRow(number, None, None, None, "Expected exactly eight columns.")
    raw = dict(zip(CSV_COLUMNS, fields, strict=True))
    try:
        product_id = UUID(raw["product_id"])
        if str(product_id) != raw["product_id"].lower():
            raise ValueError
    except ValueError:
        return ParsedRow(number, None, None, None, "Use an internal product UUID.")
    try:
        day = date.fromisoformat(raw["business_date"])
        if day.isoformat() != raw["business_date"]:
            raise ValueError
    except ValueError:
        return ParsedRow(number, product_id, None, None, "Use a valid UTC business date (YYYY-MM-DD).")
    try:
        completed_origin(day, now)
    except HTTPException:
        return ParsedRow(number, product_id, day, None, "Use a completed UTC business date.")
    value = raw["units_sold"]
    if value and not re.fullmatch(r"[0-9]{1,16}", value):
        return ParsedRow(number, product_id, day, None, "Units must be a nonnegative whole number or blank for unknown coverage.")
    if raw["attested"] not in ("true", "false"):
        return ParsedRow(number, product_id, day, None, "Attested must be true or false.")
    try:
        entry = SalesEntry(
            product_id=product_id, business_date=day, base_unit=raw["base_unit"],
            units_sold=int(value) if value else None, source_kind=raw["source_kind"],
            source_reference=raw["source_reference"] or None, coverage_status=raw["coverage_status"],
            attested=raw["attested"] == "true",
        )
    except ValidationError as exc:
        field = exc.errors()[0]["loc"]
        message = f"Check {field[0]}." if field else "Check quantity, coverage, source and attestation."
        return ParsedRow(number, product_id, day, None, message)
    return ParsedRow(number, product_id, day, entry, None)


def parse_upload(data: CsvUpload, now: datetime) -> tuple[list[ParsedRow], str]:
    try:
        content = data.csv_text.encode("utf-8")
    except UnicodeError:
        raise HTTPException(422, "CSV must contain valid UTF-8 text.") from None
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(413, "CSV exceeds the 256 KiB limit.")
    if "\x00" in data.csv_text:
        raise HTTPException(422, "CSV must contain valid UTF-8 text.")
    reader = csv.reader(io.StringIO(data.csv_text.removeprefix("\ufeff"), newline=""), strict=True)
    try:
        if tuple(next(reader, [])) != CSV_COLUMNS:
            raise HTTPException(422, "CSV columns must match the sales template.")
        rows = []
        for number, fields in enumerate(reader, 2):
            if len(rows) >= MAX_CSV_ROWS:
                raise HTTPException(413, "CSV exceeds the 500-row limit.")
            rows.append(parse_row(number, fields, now))
    except csv.Error:
        raise HTTPException(422, "CSV structure is invalid.") from None
    if not rows:
        raise HTTPException(422, "CSV must contain at least one data row.")
    return rows, hashlib.sha256(content).hexdigest()


def products_for(db: Session, workspace: UUID, rows: list[ParsedRow], *, lock: bool = False):
    ids = {row.product_id for row in rows if row.product_id is not None}
    query = select(Product).where(Product.workspace_id == workspace, Product.id.in_(ids)).order_by(Product.id)
    if lock:
        # Resolve tombstones in a fresh snapshot after any competing delete.
        db.scalars(query.with_only_columns(Product.id).with_for_update()).all()
    return {product.id: product for product in db.scalars(query.where(Product.in_catalog()))}


def build_preview(db: Session, workspace: UUID, data: CsvUpload, rows: list[ParsedRow], content_hash: str,
                  products: dict[UUID, Product]) -> ImportPreview:
    pairs = [(row.product_id, row.day) for row in rows if row.product_id is not None and row.day is not None]
    duplicates = Counter(pairs)
    current = effective_for_pairs(db, workspace, {(key, day) for key, day in pairs if key in products})
    feedback = []
    for row in rows:
        product = products.get(row.product_id)
        entry = row.entry
        existing = current.get((row.product_id, row.day))
        status, message = "invalid", row.issue
        if duplicates[(row.product_id, row.day)] > 1:
            message = "Duplicate product and business date in this file."
        elif row.product_id is not None and product is None:
            message = "Product not found in this workspace."
        elif entry is not None and product is not None:
            if product.base_unit != entry.base_unit:
                message = "Base unit differs from the current product."
            elif existing is None:
                status, message = "new", "New daily observation."
            elif matches_entry(existing, entry):
                status, message = "identical", "Matches the current observation; no new revision."
            else:
                status, message = "conflict", "Sales differ for this date. Submit an explicit correction."
        feedback.append(PreviewRow(
            row_number=row.number, product_id=row.product_id, product_name=product.name if product else None,
            sku=product.sku if product else None, business_date=row.day, base_unit=entry.base_unit if entry else None,
            units_sold=entry.units_sold if entry else None, coverage_status=entry.coverage_status if entry else None,
            source_kind=entry.source_kind if entry else None, attested=entry.attested if entry else None,
            existing_revision=existing.revision if existing else None, status=status, message=message or "Invalid row.",
        ))
    counts = Counter(row.status for row in feedback)
    ids = {row.product_id for row in rows if row.product_id is not None}
    days = [row.day for row in rows if row.day is not None]
    valid = counts["new"] + counts["identical"]
    fingerprint = digest({"workspace": str(workspace), "filename": data.filename, "content_sha256": content_hash,
                          "rows": [row.model_dump(mode="json") for row in feedback]})
    return ImportPreview(
        filename=data.filename, content_sha256=content_hash, preview_digest=fingerprint, total_rows=len(rows),
        valid_rows=valid, invalid_rows=counts["invalid"], new_rows=counts["new"], identical_rows=counts["identical"],
        conflict_rows=counts["conflict"], duplicate_rows=sum(count for count in duplicates.values() if count > 1),
        matched_products=len(products), unmatched_products=len(ids - products.keys()),
        explicit_zero_rows=sum(row.entry is not None and row.entry.units_sold == 0 for row in rows),
        attested_rows=sum(row.entry is not None and row.entry.attested for row in rows),
        date_start=min(days, default=None), date_end=max(days, default=None),
        can_commit=valid == len(rows), rows=feedback,
    )


def preview_import(db: Session, workspace: UUID, data: CsvUpload) -> ImportPreview:
    rows, content_hash = parse_upload(data, datetime.now(UTC))
    return build_preview(db, workspace, data, rows, content_hash, products_for(db, workspace, rows))


def get_import(db: Session, workspace: UUID, import_id: UUID) -> ImportRead:
    record = db.scalar(select(SalesImport).where(SalesImport.workspace_id == workspace, SalesImport.id == import_id))
    if record is None:
        raise HTTPException(404, "Sales import not found.")
    return ImportRead.model_validate(record)


def commit_import(db: Session, workspace: UUID, subject: UUID, data: CsvCommit) -> ImportRead:
    rows, content_hash = parse_upload(data, datetime.now(UTC))
    request_hash = digest({"filename": data.filename, "content_sha256": content_hash,
                           "preview_digest": data.preview_digest, "confirmed": True})

    def existing_import():
        record = db.scalar(select(SalesImport).where(SalesImport.workspace_id == workspace,
                                                     SalesImport.idempotency_key == data.idempotency_key))
        if record is None:
            return None
        if record.request_hash != request_hash:
            raise HTTPException(409, "This import key was already used for a different CSV.")
        return ImportRead.model_validate(record)

    try:
        prior = existing_import()
        if prior is not None:
            db.commit()
            return prior
        products = products_for(db, workspace, rows, lock=True)
        prior = existing_import()
        if prior is not None:
            db.commit()
            return prior
        preview = build_preview(db, workspace, data, rows, content_hash, products)
        if preview.preview_digest != data.preview_digest:
            raise HTTPException(409, "Import preview changed. Preview the CSV again.")
        if not preview.can_commit:
            raise HTTPException(409, "Resolve all invalid or conflicting CSV rows before importing.")
        batch = SalesImport(workspace_id=workspace, actor_subject=subject, idempotency_key=data.idempotency_key,
                             request_hash=request_hash, filename=data.filename, content_sha256=content_hash,
                             csv_text=data.csv_text, row_count=preview.total_rows, created_count=preview.new_rows,
                             identical_count=preview.identical_rows)
        db.add(batch)
        db.flush()
        for row, feedback in zip(rows, preview.rows, strict=True):
            if feedback.status != "new":
                continue
            entry = row.entry
            if entry is None:
                raise ValueError("Validated import row has no entry.")
            key = uuid5(batch.id, str(row.number))
            db.add(new_observation(workspace, subject, entry, key,
                                   digest({"entry": entry.model_dump(mode="json"), "import_id": str(batch.id), "row": row.number}),
                                   import_id=batch.id, import_row=row.number))
        db.flush()
        result = ImportRead.model_validate(batch)
        db.commit()
        return result
    except IntegrityError as exc:
        db.rollback()
        prior = existing_import()
        if prior is not None:
            return prior
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint in {"daily_sales_observations_pkey", "uq_daily_sales_workspace_key", "uq_sales_import_workspace_key"}:
            raise HTTPException(409, "Import preview changed. Preview the CSV again.") from None
        raise
    except Exception:
        db.rollback()
        raise
