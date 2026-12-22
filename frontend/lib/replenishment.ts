import { isId } from "./inventory";
import { isBusinessDate, isReadiness, type Readiness } from "./sales";

type Fields = {
  supplier_id: string; base_unit: string; terms_updated_at: string;
  lead_time_basis: "calendar_days" | "business_days"; review_days: number;
  safety_stock_units: number; order_multiple: number;
  reservation_mode: "strict" | "owner_attests_no_reservations";
};
export type PolicyWrite = Fields & { approved: true; expected_revision: number };
export type Policy = Fields & {
  revision: number; approved_by: string; approved_at: string; lead_time_days: number; minimum_order_quantity: number;
};
type Terms = {
  supplier_name: string; supplier_id: string; active: boolean; terms_updated_at: string; minimum_order_quantity: number;
  lead_time_days: number | null; lead_time_status: "missing" | "configured" | "invalid";
};
type Inbound = {
  confirmed_units: string | null; undated_lines: number | null; overdue_lines: number | null; issues: string[];
};
type Delivery = {
  order_id: string; supplier_id: string; base_unit: string; status: "ordered" | "partially_received";
  ordered_quantity: number; received_quantity: number; cancelled_quantity: number; outstanding_quantity: number;
  expected_delivery_date: string | null; delivery_status: "scheduled" | "overdue" | "unknown";
};
export type Schedule = Inbound & { product_id: string; business_date_utc: string; base_unit: string; lines: Delivery[] };
export type Planning = {
  product_id: string; business_date_utc: string; base_unit: string; on_hand: number | null;
  reserved_units: null; inventory_position: null; available_to_promise: null;
  estimated_delivery_date: string | null; preferred_supplier_id: string | null;
  suppliers: Terms[]; inbound: Inbound; forecast_readiness: Readiness;
  policy_status: "unconfigured" | "approved" | "stale"; policy_revision: number | null;
  planning_stock_basis: "owner_attested_on_hand" | null; status: "ready" | "blocked"; reason_codes: string[];
};

const object = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const id = (v: unknown) => typeof v === "string" && isId(v);
const dateTime = (v: unknown) => typeof v === "string" && Number.isFinite(Date.parse(v));
const count = (v: unknown, min = 0): v is number => typeof v === "number" && Number.isSafeInteger(v) && v >= min;
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === "string");

export function isPolicyResult(v: unknown): v is { product_id: string; policy: Policy | null } {
  if (!object(v) || !id(v.product_id)) return false;
  const p = v.policy;
  return p === null || (object(p) && id(p.supplier_id) && typeof p.base_unit === "string" && dateTime(p.terms_updated_at)
    && count(p.revision, 1) && id(p.approved_by) && dateTime(p.approved_at) && count(p.lead_time_days)
    && count(p.minimum_order_quantity, 1) && count(p.review_days, 1) && count(p.safety_stock_units)
    && count(p.order_multiple, 1) && (p.lead_time_basis === "calendar_days" || p.lead_time_basis === "business_days")
    && (p.reservation_mode === "strict" || p.reservation_mode === "owner_attests_no_reservations"));
}

function inbound(v: unknown): boolean {
  return object(v) && strings(v.issues) && (v.issues.length
    ? v.confirmed_units === null && v.undated_lines === null && v.overdue_lines === null
    : typeof v.confirmed_units === "string" && /^\d+$/.test(v.confirmed_units) && count(v.undated_lines) && count(v.overdue_lines));
}

export function isSchedule(v: unknown): v is Schedule {
  if (!object(v) || !id(v.product_id) || typeof v.base_unit !== "string" || !isBusinessDate(v.business_date_utc)
    || !Array.isArray(v.lines) || !inbound(v)) return false;
  return strings(v.issues) && (!v.issues.length || !v.lines.length) && v.lines.every((r: unknown) => object(r) && id(r.order_id)
    && id(r.supplier_id) && r.base_unit === v.base_unit && (r.status === "ordered" || r.status === "partially_received")
    && count(r.ordered_quantity, 1) && count(r.received_quantity) && count(r.cancelled_quantity)
    && count(r.outstanding_quantity, 1) && r.ordered_quantity - r.received_quantity - r.cancelled_quantity === r.outstanding_quantity
    && (r.expected_delivery_date === null ? r.delivery_status === "unknown" : isBusinessDate(r.expected_delivery_date)
      && (r.delivery_status === "scheduled" || r.delivery_status === "overdue")));
}

export function isPlanning(v: unknown): v is Planning {
  return object(v) && id(v.product_id) && typeof v.base_unit === "string" && isBusinessDate(v.business_date_utc)
    && (v.on_hand === null || count(v.on_hand)) && v.reserved_units === null && v.inventory_position === null
    && v.available_to_promise === null && (v.estimated_delivery_date === null || isBusinessDate(v.estimated_delivery_date))
    && (v.preferred_supplier_id === null || id(v.preferred_supplier_id)) && Array.isArray(v.suppliers)
    && v.suppliers.every((s: unknown) => object(s) && id(s.supplier_id) && typeof s.supplier_name === "string" && typeof s.active === "boolean"
      && dateTime(s.terms_updated_at) && count(s.minimum_order_quantity, 1) && (s.lead_time_days === null || count(s.lead_time_days))
      && (s.lead_time_status === "configured" || s.lead_time_status === "missing" || s.lead_time_status === "invalid"))
    && inbound(v.inbound) && isReadiness(v.forecast_readiness) && v.forecast_readiness.product_id === v.product_id
    && (v.policy_status === "unconfigured" || v.policy_status === "approved" || v.policy_status === "stale")
    && (v.policy_revision === null || count(v.policy_revision, 1))
    && (v.planning_stock_basis === null || v.planning_stock_basis === "owner_attested_on_hand")
    && strings(v.reason_codes) && (v.reason_codes.length ? v.status === "blocked" : v.status === "ready");
}

type Calculation = {
  daily_expectation: string; lead_time_demand: string; review_period_demand: string;
  safety_stock_label: "Owner-configured fixed safety stock"; planning_stock: number;
  reorder_point: string; below_reorder_point: boolean; order_up_to_target: string;
  minimum_extra_units: string | null; multiple_extra_units: string | null;
  eligible_inbound: string; excluded_order_ids: string[]; raw_gap: string; extra_units: string | null;
  timing_warnings: ("shortfall_before_arrival" | "shortfall_from_arrival_day")[]; explanation: string;
};

export type Recommendation = {
  readiness: Planning; policy: Policy | null; inbound_lines: Delivery[]; model_name: "MA(28)";
  model_version: string; protection_days: number | null; blockers: string[];
} & (
  | { status: "blocked" | "unavailable"; recommended_quantity: null; calculation: Calculation | null }
  | { status: "ready_no_order_needed" | "ready_with_recommendation"; recommended_quantity: number; calculation: Calculation }
);

function isCalculation(v: unknown): v is Calculation {
  // Exact nonnegative integers or fractions. Never parse as floating-point quantities.
  const exact = (x: unknown) => typeof x === "string" && /^\d+(\/[1-9]\d*)?$/.test(x);
  return object(v) && [v.daily_expectation, v.lead_time_demand, v.review_period_demand,
    v.reorder_point, v.order_up_to_target, v.raw_gap].every(exact)
    && [v.minimum_extra_units, v.multiple_extra_units, v.extra_units].every(x => x === null || exact(x)) && count(v.planning_stock)
    && v.safety_stock_label === "Owner-configured fixed safety stock" && typeof v.below_reorder_point === "boolean"
    && typeof v.eligible_inbound === "string" && /^\d+$/.test(v.eligible_inbound)
    && strings(v.excluded_order_ids) && v.excluded_order_ids.every(id) && typeof v.explanation === "string"
    && strings(v.timing_warnings) && v.timing_warnings.every(w =>
      w === "shortfall_before_arrival" || w === "shortfall_from_arrival_day");
}

export function isRecommendation(v: unknown): v is Recommendation {
  if (!object(v) || !isPlanning(v.readiness) || !strings(v.blockers) || v.model_name !== "MA(28)"
    || typeof v.model_version !== "string" || !(v.protection_days === null || count(v.protection_days, 1))) return false;
  const r = v.readiness;
  const approval = { product_id: r.product_id, policy: v.policy };
  if (!isPolicyResult(approval) || (approval.policy?.revision ?? null) !== r.policy_revision
    || (approval.policy?.supplier_id ?? null) !== r.preferred_supplier_id
    || !isSchedule({ ...r.inbound, product_id: r.product_id, business_date_utc: r.business_date_utc,
      base_unit: r.base_unit, lines: v.inbound_lines })) return false;
  if (v.calculation !== null && !isCalculation(v.calculation)) return false;
  if (v.status === "blocked" || v.status === "unavailable") return v.recommended_quantity === null && v.blockers.length > 0;
  return !v.blockers.length && r.status === "ready" && r.policy_status === "approved"
    && r.planning_stock_basis === "owner_attested_on_hand" && approval.policy?.reservation_mode === "owner_attests_no_reservations"
    && approval.policy.base_unit === r.base_unit && approval.policy.lead_time_basis === "calendar_days"
    && v.protection_days === approval.policy.review_days + approval.policy.lead_time_days && v.protection_days <= 28
    && v.calculation !== null && v.calculation.planning_stock === r.on_hand && v.calculation.extra_units !== null
    && (v.status === "ready_no_order_needed" ? v.recommended_quantity === 0 && !v.calculation.timing_warnings.length
      : v.status === "ready_with_recommendation" && count(v.recommended_quantity, 1));
}
