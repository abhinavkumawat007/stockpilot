"""Bounded customer sales input and private audit/readiness contracts."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from app.schemas.catalog import BaseUnit, ListParams, UtcTimestamp, trim_spaces
from app.schemas.forecasting import ForecastReadinessParams
from app.schemas.movements import MAX_QUANTITY


MAX_CSV_BYTES = 262_144
MAX_CSV_ROWS = 500
MAX_IMPORT_BODY_BYTES = 1_048_576
MAX_ENTRY_BODY_BYTES = 32_768
CSV_COLUMNS = ("product_id", "business_date", "base_unit", "units_sold", "source_kind", "source_reference",
               "coverage_status", "attested")

CoverageStatus = Literal["complete", "partial", "unknown"]
SourceKind = Literal["customer_sales_report", "customer_sales_events", "unknown"]
Provenance = Literal["user_attested", "recorded_verification", "unverified"]
RowStatus = Literal["new", "identical", "conflict", "invalid"]
Quantity = Annotated[int, Field(strict=True, ge=0, le=MAX_QUANTITY)]
SourceReference = Annotated[str, Field(min_length=1, max_length=256, pattern=r"^[^\x00-\x1f\x7f]+$"), BeforeValidator(trim_spaces)]
Hash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


def iso_date(value):
    return ForecastReadinessParams.iso_business_date(value)


BusinessDate = Annotated[date, BeforeValidator(iso_date)]


class SalesValues(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_unit: BaseUnit
    units_sold: Quantity | None
    coverage_status: CoverageStatus
    source_kind: SourceKind
    source_reference: SourceReference | None = None
    attested: bool = Field(strict=True)

    @model_validator(mode="after")
    def validate_coverage(self):
        if (self.coverage_status == "complete" and self.units_sold is None
                or self.coverage_status == "unknown" and self.units_sold is not None):
            raise ValueError("Complete coverage requires units; unknown coverage requires null.")
        if self.attested and (self.coverage_status != "complete" or self.source_kind == "unknown"):
            raise ValueError("Attestation requires complete coverage and a customer-sales source.")
        return self


class SalesEntry(SalesValues):
    product_id: UUID
    business_date: BusinessDate


class ManualSale(SalesEntry):
    idempotency_key: UUID


class SaleCorrection(SalesValues):
    idempotency_key: UUID
    expected_revision: int = Field(strict=True, ge=1, le=2147483646)
    correction_reason: Annotated[str, Field(min_length=1, max_length=1000, pattern=r"^[^\x00-\x1f\x7f]+$"),
                                 BeforeValidator(trim_spaces)]


class SalesListParams(ListParams):
    product_id: UUID | None = None
    from_date: BusinessDate | None = None
    to_date: BusinessDate | None = None

    @model_validator(mode="after")
    def valid_range(self):
        if self.from_date is not None and self.to_date is not None and self.from_date > self.to_date:
            raise ValueError("From date cannot follow to date.")
        return self


class SalesRead(BaseModel):
    product_id: UUID
    product_name: str
    sku: str
    business_date: date
    business_timezone: Literal["UTC"]
    revision: int
    previous_revision: int | None
    base_unit: str
    units_sold: int | None
    coverage_status: CoverageStatus
    source_kind: SourceKind
    source_reference: str | None
    reported_source_reference: str | None
    provenance: Provenance
    ingestion_method: Literal["manual", "csv"] | None
    recorded_by_subject: UUID | None
    verified_by_subject: UUID | None
    verified_at: UtcTimestamp | None
    created_at: UtcTimestamp
    correction_reason: str | None
    import_id: UUID | None
    import_row: int | None


class CsvUpload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=128, pattern=r"^[^/\\\x00-\x1f\x7f]+$")
    csv_text: str = Field(min_length=1, max_length=MAX_IMPORT_BODY_BYTES)

    @field_validator("filename")
    @classmethod
    def csv_filename(cls, value):
        if not value.lower().endswith(".csv") or value != value.strip():
            raise ValueError("Provide a CSV filename.")
        return value


class CsvCommit(CsvUpload):
    preview_digest: Hash
    idempotency_key: UUID
    confirmed: Literal[True]

    @field_validator("confirmed", mode="before")
    @classmethod
    def explicit_confirmation(cls, value):
        if value is not True:
            raise ValueError("Explicit confirmation is required.")
        return value


class PreviewRow(BaseModel):
    row_number: int
    product_id: UUID | None = None
    product_name: str | None = None
    sku: str | None = None
    business_date: date | None = None
    base_unit: str | None = None
    units_sold: int | None = None
    coverage_status: CoverageStatus | None = None
    source_kind: SourceKind | None = None
    attested: bool | None = None
    existing_revision: int | None = None
    status: RowStatus
    message: str


class ImportPreview(BaseModel):
    filename: str
    content_sha256: Hash
    preview_digest: Hash
    total_rows: int
    valid_rows: int
    invalid_rows: int
    new_rows: int
    identical_rows: int
    conflict_rows: int
    duplicate_rows: int
    matched_products: int
    unmatched_products: int
    explicit_zero_rows: int
    attested_rows: int
    date_start: date | None
    date_end: date | None
    can_commit: bool
    rows: list[PreviewRow]


class ImportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    content_sha256: Hash
    row_count: int
    created_count: int
    identical_count: int
    created_at: UtcTimestamp
