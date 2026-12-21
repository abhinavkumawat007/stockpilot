import { isId } from "./inventory";

export const csvColumns = ["product_id", "business_date", "base_unit", "units_sold", "source_kind", "source_reference", "coverage_status", "attested"] as const;
export const maxCsvBytes = 262_144;
export const coverageLabels = { complete: "Complete", partial: "Partial", unknown: "Unknown" } as const;
export const sourceLabels = { customer_sales_report: "Customer sales report", customer_sales_events: "Customer sales events", unknown: "Unknown source" } as const;
export const provenanceLabels = { user_attested: "User-attested", recorded_verification: "Recorded verification", unverified: "Unverified" } as const;
export type SalesValues = {
  base_unit: string; units_sold: number | null; coverage_status: keyof typeof coverageLabels;
  source_kind: keyof typeof sourceLabels; source_reference: string | null; attested: boolean;
};
export type Sale = Omit<SalesValues, "attested"> & {
  product_id: string; product_name: string; sku: string; business_date: string; business_timezone: "UTC";
  revision: number; previous_revision: number | null; reported_source_reference: string | null;
  provenance: keyof typeof provenanceLabels; ingestion_method: "manual" | "csv" | null;
  recorded_by_subject: string | null; verified_by_subject: string | null; verified_at: string | null;
  created_at: string; correction_reason: string | null; import_id: string | null; import_row: number | null;
};
export type CsvUpload = { filename: string; csv_text: string };
export type PreviewRow = {
  row_number: number; product_id: string | null; product_name: string | null; sku: string | null;
  business_date: string | null; base_unit: string | null; units_sold: number | null;
  coverage_status: Sale["coverage_status"] | null; source_kind: Sale["source_kind"] | null;
  attested: boolean | null; existing_revision: number | null;
  status: "new" | "identical" | "conflict" | "invalid"; message: string;
};
const previewCounts = ["total_rows", "valid_rows", "invalid_rows", "new_rows", "identical_rows", "conflict_rows",
  "duplicate_rows", "matched_products", "unmatched_products", "explicit_zero_rows", "attested_rows"] as const;
export type ImportPreview = Record<(typeof previewCounts)[number], number> & {
  filename: string; content_sha256: string; preview_digest: string; date_start: string | null; date_end: string | null;
  can_commit: boolean; rows: PreviewRow[];
};
export type ImportResult = {
  id: string; filename: string; content_sha256: string; row_count: number; created_count: number; identical_count: number; created_at: string;
};
const readinessCounts = ["verified_days", "user_attested_days", "recorded_verification_days", "missing_days",
  "incomplete_days", "unverified_days", "unit_mismatch_days", "invalid_days"] as const;
export type Readiness = Record<(typeof readinessCounts)[number], number> & {
  product_id: string; forecast_origin: string; business_timezone: "UTC"; status: "ready" | "insufficient_data";
  required_history_days: 28; forecast_horizon_days: 28; coverage_start: string | null; coverage_end: string | null;
  reason_codes: string[]; next_action: "none" | "import_verified_sales" | "resolve_sales_observations";
};
const object = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const str = (v: unknown): v is string => typeof v === "string";
const id = (v: unknown) => str(v) && isId(v);
const count = (v: unknown) => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const nullable = (check: (v: unknown) => boolean, v: unknown) => v === null || check(v);
const member = (labels: object, v: unknown) => str(v) && Object.hasOwn(labels, v);
const hash = (v: unknown) => str(v) && /^[0-9a-f]{64}$/.test(v);
export const isBusinessDate = (v: unknown) => str(v) && /^\d{4}-\d{2}-\d{2}$/.test(v)
  && !Number.isNaN(Date.parse(v)) && new Date(v).toISOString().slice(0, 10) === v;
export const completedDate = () => new Date(Date.now() - 86_400_000).toISOString().slice(0, 10);

export function isSale(v: unknown): v is Sale {
  return object(v) && id(v.product_id) && [v.product_name, v.sku, v.base_unit, v.created_at].every(str)
    && isBusinessDate(v.business_date) && v.business_timezone === "UTC" && count(v.revision)
    && nullable(count, v.previous_revision) && nullable(count, v.units_sold)
    && member(coverageLabels, v.coverage_status) && member(sourceLabels, v.source_kind)
    && member(provenanceLabels, v.provenance) && [v.source_reference, v.reported_source_reference, v.verified_at, v.correction_reason].every((x) => nullable(str, x))
    && (v.ingestion_method === null || v.ingestion_method === "manual" || v.ingestion_method === "csv")
    && [v.recorded_by_subject, v.verified_by_subject, v.import_id].every((x) => nullable(id, x))
    && nullable(count, v.import_row);
}
function isPreviewRow(v: unknown): v is PreviewRow {
  return object(v) && count(v.row_number) && nullable(id, v.product_id) && nullable(isBusinessDate, v.business_date)
    && [v.product_name, v.sku, v.base_unit].every((x) => nullable(str, x))
    && nullable(count, v.units_sold) && nullable(count, v.existing_revision)
    && nullable((x) => member(coverageLabels, x), v.coverage_status)
    && nullable((x) => member(sourceLabels, x), v.source_kind)
    && (v.attested === null || typeof v.attested === "boolean")
    && str(v.status) && ["new", "identical", "conflict", "invalid"].includes(v.status) && str(v.message);
}
export function isImportPreview(v: unknown): v is ImportPreview {
  return object(v) && str(v.filename) && hash(v.content_sha256) && hash(v.preview_digest)
    && previewCounts.every((key) => count(v[key])) && nullable(isBusinessDate, v.date_start)
    && nullable(isBusinessDate, v.date_end) && typeof v.can_commit === "boolean"
    && Array.isArray(v.rows) && v.rows.every(isPreviewRow);
}
export function isImportResult(v: unknown): v is ImportResult {
  return object(v) && id(v.id) && str(v.filename) && hash(v.content_sha256) && str(v.created_at)
    && [v.row_count, v.created_count, v.identical_count].every(count);
}
export function isReadiness(v: unknown): v is Readiness {
  return object(v) && id(v.product_id) && isBusinessDate(v.forecast_origin) && v.business_timezone === "UTC"
    && (v.status === "ready" || v.status === "insufficient_data") && v.required_history_days === 28 && v.forecast_horizon_days === 28
    && readinessCounts.every((key) => count(v[key])) && nullable(isBusinessDate, v.coverage_start)
    && nullable(isBusinessDate, v.coverage_end) && Array.isArray(v.reason_codes) && v.reason_codes.every(str)
    && str(v.next_action) && ["none", "import_verified_sales", "resolve_sales_observations"].includes(v.next_action);
}

type DailyPrediction = { target_date: string; horizon_step: number; predicted_units: number; base_unit: string };
export type Forecast = Readiness & {
  generated_at: string; historical_observation_count: number; source_day_counts: Partial<Record<keyof typeof sourceLabels, number>>;
  forecast: null | { model_name: "MA(28)"; model_version: "1"; historical_units_sold: string;
    average_daily_units: number; total_predicted_units: string; predictions: DailyPrediction[]; limitation: string };
};
export function isForecast(value: unknown): value is Forecast {
  if (!object(value)) return false;
  const extra = value;
  if (!isReadiness(value)) return false;
  if (!str(extra.generated_at) || !Number.isFinite(Date.parse(extra.generated_at))
    || extra.historical_observation_count !== 28 - value.missing_days || !object(extra.source_day_counts)
    || !Object.entries(extra.source_day_counts).every(([source, n]) => Object.hasOwn(sourceLabels, source) && count(n))) return false;
  const f = extra.forecast;
  if (value.status === "insufficient_data") return f === null;
  if (!object(f) || value.verified_days !== 28 || f.model_name !== "MA(28)" || f.model_version !== "1"
    || !str(f.historical_units_sold) || !/^\d+$/.test(f.historical_units_sold) || f.total_predicted_units !== f.historical_units_sold
    || typeof f.average_daily_units !== "number" || !Number.isFinite(f.average_daily_units) || f.average_daily_units < 0
    || !str(f.limitation) || !Array.isArray(f.predictions) || f.predictions.length !== 28) return false;
  const origin = Date.parse(value.forecast_origin);
  return f.predictions.every((p: unknown, index: number) => object(p) && p.horizon_step === index + 1
    && p.target_date === new Date(origin + (index + 1) * 86_400_000).toISOString().slice(0, 10)
    && p.predicted_units === f.average_daily_units && str(p.base_unit) && p.base_unit.length > 0);
}

export type ChallengerUnavailable = {
  status: "unavailable"; requested_strategy: "lightgbm"; model_id: string; model_version: string;
  strategy_used: null; forecast: null; reason_codes: string[]; readiness: Readiness;
};

export function isChallengerUnavailable(value: unknown): value is ChallengerUnavailable {
  return object(value) && value.status === "unavailable" && value.requested_strategy === "lightgbm"
    && value.model_id === "lightgbm_direct_final" && str(value.model_version) && value.model_version.length > 0
    && value.strategy_used === null && value.forecast === null && !("predictions" in value)
    && Array.isArray(value.reason_codes) && value.reason_codes.includes("research_only")
    && value.reason_codes.every(str) && isReadiness(value.readiness);
}

export const reasons: Record<string, string> = {
  sales_history_unavailable: "No sales history in this window.", missing_dates: "Some dates are missing.",
  incomplete_coverage: "Some days have incomplete coverage.", unverified_provenance: "Some days lack eligible attestation or recorded verification.",
  unit_mismatch: "Some observations use a different base unit.", invalid_observation: "Some observations are invalid.",
};

type ForecastSnapshot = Forecast & {
  history: { business_date: string; units_sold: number; revision: number }[];
};

export function isForecastSnapshot(value: unknown): value is ForecastSnapshot {
  if (!isForecast(value) || !("history" in value) || !Array.isArray(value.history)) return false;
  if (!value.forecast) return value.history.length === 0;
  const origin = Date.parse(value.forecast_origin);
  let total = BigInt(0);
  if (value.history.length !== 28) return false;
  for (const [index, row] of value.history.entries()) {
    if (!object(row) || !str(row.business_date) || !isBusinessDate(row.business_date)
      || Date.parse(row.business_date) !== origin + (index - 27) * 86_400_000
      || typeof row.units_sold !== "number" || !count(row.units_sold)
      || typeof row.revision !== "number" || !count(row.revision) || row.revision < 1) return false;
    total += BigInt(row.units_sold);
  }
  return total.toString() === value.forecast.historical_units_sold;
}
