import { isId } from "./inventory";
import { isRecommendation, type Recommendation } from "./replenishment";
import { isBusinessDate } from "./sales";

export type Scenario = {
  demand_change_percent: number;
  delay_order_id?: string;
  delay_days?: number;
  supplier_id?: string;
  order_quantity?: number;
  order_date?: string;
  base_unit?: string;
};
export type SimulationRequest = { planning_date: string; policy_revision: number; scenarios: Scenario[] };
type Day = {
  business_date: string; expected_sales: string; cumulative_expected_sales: string;
  confirmed_inbound: string; cumulative_confirmed_inbound: string;
  hypothetical_inbound: number; cumulative_hypothetical_inbound: number;
  net_coverage: string; safety_stock_units: number; negative: boolean;
  below_safety_stock: boolean; conditional_after_deficit: boolean;
};
export type Coverage = {
  classification: "negative_coverage" | "below_safety_stock" | "covered";
  days: Day[]; first_negative_date: string | null; minimum_net_coverage: string;
  peak_cumulative_deficit: string; days_below_safety_stock: number; ending_net_coverage: string;
  excluded_order_ids: string[]; delayed_delivery_date: string | null;
  hypothetical_arrival: string | null; hypothetical_outside_horizon: boolean;
};
type Comparison = {
  inputs: Required<{ [K in keyof Scenario]: Scenario[K] | null }>;
  projection: Coverage; minimum_change: string; deficit_change: string;
  ending_change: string; below_threshold_days_change: number;
};
export type Exposure = {
  evidence: Recommendation; blockers: string[]; assumptions: string;
} & (
  | { status: "blocked" | "unavailable"; baseline: null; comparisons: [] }
  | { status: "ready"; baseline: Coverage; comparisons: Comparison[] }
);

const object = (v: unknown): v is Record<string, unknown> => typeof v === "object" && !!v && !Array.isArray(v);
const exact = (v: unknown) => typeof v === "string" && /^-?\d+(\/[1-9]\d*)?$/.test(v);
const integer = (v: unknown, min = 0, max = Number.MAX_SAFE_INTEGER) =>
  typeof v === "number" && Number.isSafeInteger(v) && v >= min && v <= max;
const nullableDate = (v: unknown) => v === null || isBusinessDate(v);
const id = (v: unknown) => typeof v === "string" && isId(v);

function coverage(v: unknown, start: string): boolean {
  return object(v) && ["covered", "negative_coverage", "below_safety_stock"].some(s => s === v.classification)
    && nullableDate(v.first_negative_date) && nullableDate(v.delayed_delivery_date) && nullableDate(v.hypothetical_arrival)
    && typeof v.hypothetical_outside_horizon === "boolean" && integer(v.days_below_safety_stock, 0, 28)
    && [v.minimum_net_coverage, v.peak_cumulative_deficit, v.ending_net_coverage].every(exact)
    && Array.isArray(v.excluded_order_ids) && v.excluded_order_ids.every(id)
    && Array.isArray(v.days) && v.days.length === 28 && v.days.every((d: unknown, i: number) => object(d)
      && d.business_date === new Date(Date.parse(start) + i * 86400000).toISOString().slice(0, 10)
      && [d.expected_sales, d.cumulative_expected_sales, d.net_coverage].every(exact)
      && [d.confirmed_inbound, d.cumulative_confirmed_inbound].every(x => typeof x === "string" && /^\d+$/.test(x))
      && integer(d.hypothetical_inbound) && integer(d.cumulative_hypothetical_inbound) && integer(d.safety_stock_units)
      && [d.negative, d.below_safety_stock, d.conditional_after_deficit].every(x => typeof x === "boolean"));
}

function inputs(v: unknown): boolean {
  return object(v) && integer(v.demand_change_percent, -100, 100) && integer(v.delay_days, 0, 28)
    && (v.delay_order_id === null || id(v.delay_order_id)) && nullableDate(v.order_date)
    && (v.supplier_id === null || id(v.supplier_id)) && (v.order_quantity === null || integer(v.order_quantity, 1))
    && (v.base_unit === null || typeof v.base_unit === "string");
}

export function isExposure(v: unknown): v is Exposure {
  if (!object(v) || !isRecommendation(v.evidence) || typeof v.assumptions !== "string" || !Array.isArray(v.blockers)
    || !v.blockers.every((b: unknown) => typeof b === "string") || !Array.isArray(v.comparisons)) return false;
  if (v.status === "blocked" || v.status === "unavailable")
    return v.baseline === null && v.blockers.length > 0 && v.comparisons.length === 0;
  const start = v.evidence.readiness.business_date_utc;
  return v.status === "ready" && v.evidence.readiness.status === "ready" && v.evidence.policy !== null
    && v.evidence.calculation !== null && !v.blockers.length && coverage(v.baseline, start)
    && v.comparisons.length <= 3 && v.comparisons.every((c: unknown) => object(c) && inputs(c.inputs)
      && coverage(c.projection, start) && [c.minimum_change, c.deficit_change, c.ending_change].every(exact)
      && integer(c.below_threshold_days_change, -28, 28));
}
