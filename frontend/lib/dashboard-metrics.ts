export const overviewMetrics = {
  products: {
    title: "Products", unit: "products", missing: "Product catalog needed",
    definition: "Active products in the workspace at the snapshot date. Each product is counted once.",
  },
  stock: {
    title: "Stock on hand", unit: "units", missing: "Inventory counts needed",
    definition: "Physical units on hand across workspace locations, including reserved stock. Incoming orders are excluded.",
  },
  low: {
    title: "Low stock", unit: "products", missing: "Stock thresholds needed",
    definition: "Active products with more than zero units on hand and at or below their reorder threshold. Out-of-stock products are excluded.",
  },
  orders: {
    title: "Open orders", unit: "orders", missing: "Purchase orders needed",
    definition: "Issued purchase orders with units still due, including partial receipts. Draft, canceled and fully received orders are excluded.",
  },
} as const;

export type OverviewMetricKey = keyof typeof overviewMetrics;
export type MetricReading = {
  /** UTC calendar date in YYYY-MM-DD format. */
  asOf: string;
  /** A non-negative safe integer, or null when the observation is missing. */
  value: number | null;
};
export type OverviewMetric =
  | { status: "ready"; current: MetricReading; previous?: MetricReading | null; history?: readonly MetricReading[] }
  | { status: "loading" | "unavailable" | "error" };
export type OverviewMetrics = Partial<Record<OverviewMetricKey, OverviewMetric>>;
export type MetricDirection = "up" | "down" | "flat";

export function isMetricCount(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

export type MetricComparison =
  | { kind: "missing" | "zero-baseline" }
  | { kind: "percent"; percent: number; direction: MetricDirection };

export function compareMetricCounts(current: number | null, previous?: number | null): MetricComparison {
  if (!isMetricCount(current) || !isMetricCount(previous)) return { kind: "missing" };
  if (previous === 0) return { kind: "zero-baseline" };
  const difference = current - previous;
  return {
    kind: "percent",
    percent: difference / previous * 100,
    direction: difference > 0 ? "up" : difference < 0 ? "down" : "flat",
  };
}

export const exactMetricFormat = { maximumFractionDigits: 0 } satisfies Intl.NumberFormatOptions;
export const compactMetricFormat = { notation: "compact", maximumFractionDigits: 1 } satisfies Intl.NumberFormatOptions;
const exact = new Intl.NumberFormat("en-US", exactMetricFormat);
const compact = new Intl.NumberFormat("en-US", compactMetricFormat);

export function formatMetricCount(value: number | null, abbreviated = false) {
  return isMetricCount(value) ? (abbreviated ? compact : exact).format(value) : "—";
}

const percent = new Intl.NumberFormat("en-US", { signDisplay: "exceptZero", maximumFractionDigits: 2 });
const compactPercent = new Intl.NumberFormat("en-US", { ...compactMetricFormat, signDisplay: "exceptZero" });

export function formatMetricPercent(value: number, abbreviated = false) {
  if (!Number.isFinite(value)) return "—";
  if (value !== 0 && Math.abs(value) < .01) return "<0.01%";
  return (abbreviated && Math.abs(value) >= 1000 ? compactPercent : percent).format(value) + "%";
}

const dateLabel = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

export function formatMetricDate(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith("0000")) return null;
  const date = new Date(value + "T00:00:00Z");
  if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== value) return null;
  return dateLabel.format(date);
}
