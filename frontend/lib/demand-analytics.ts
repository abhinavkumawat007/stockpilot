import type { ForecastPoint } from "../components/charts/advanced-types";

export type ProductId = string;
export type CategoryId = string;
export type DemandProduct = { id: ProductId; categoryId: CategoryId; name: string };
export type ReportingPeriod = { start: string; end: string };
export type SalesObservation = { productId: ProductId; date: string; unitsSold: number | null };
export type ForecastObservation = {
  productId: ProductId;
  date: string;
  units: number | null;
  bounds?: { lower: number; upper: number };
};
export type DemandForecast = {
  generatedOn: string;
  horizon: ReportingPeriod;
  target: "unit-sales" | "unconstrained-demand";
  model?: {
    id: string;
    evaluation?: { period: ReportingPeriod; metric: "mae-units" | "wape-percent"; value: number };
  };
  observations: readonly ForecastObservation[];
};
export type DemandDataset = {
  products: readonly DemandProduct[];
  sales?: { period: ReportingPeriod; observations: readonly SalesObservation[] };
  forecast?: DemandForecast;
};
export type DemandStatus = "ready" | "loading" | "unavailable" | "error";
export type DemandFilters = { period: ReportingPeriod; productId?: ProductId; categoryId?: CategoryId };

const day = 86_400_000;

function utcDay(date: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || date.startsWith("0000")) return NaN;
  const value = Date.parse(date + "T00:00:00Z");
  return Number.isFinite(value) && new Date(value).toISOString().slice(0, 10) === date ? value : NaN;
}

function dates(period?: ReportingPeriod) {
  if (!period) return null;
  const start = utcDay(period.start);
  const end = utcDay(period.end);
  return Number.isFinite(start) && Number.isFinite(end) && start <= end ? { start, end } : null;
}

export function filterDemandProducts(products: readonly DemandProduct[], { productId, categoryId }: Omit<DemandFilters, "period">) {
  return products.filter((product) => (productId === undefined || product.id === productId)
    && (categoryId === undefined || product.categoryId === categoryId));
}

function indexByDay<T extends { productId: ProductId; date: string }>(
  rows: readonly T[], products: ReadonlySet<ProductId>, period: { start: number; end: number },
) {
  const readings = new Map<number, Map<ProductId, T | null>>();
  for (const row of rows) {
    if (!products.has(row.productId)) continue;
    const date = utcDay(row.date);
    if (!Number.isFinite(date) || date < period.start || date > period.end) continue;
    const entries = readings.get(date) ?? new Map<ProductId, T | null>();
    entries.set(row.productId, entries.has(row.productId) ? null : row);
    readings.set(date, entries);
  }
  return readings;
}

function units(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value) && value >= 0;
}

function aggregate<T>(rows: ReadonlyMap<ProductId, T | null> | undefined, count: number, valueOf: (row: T) => number | null) {
  if (!rows || !count || rows.size !== count) return null;
  let total = 0;
  for (const row of rows.values()) {
    if (!row) return null;
    const value = valueOf(row);
    if (!units(value)) return null;
    total += value;
  }
  return units(total) ? total : null;
}

function summarize(points: readonly ForecastPoint[], field: "actual" | "predicted") {
  let days = 0;
  let observed = 0;
  let total = 0;
  for (const point of points) {
    const value = point[field];
    if (value === undefined) continue;
    days++;
    if (value === null) continue;
    observed++;
    total += value;
  }
  return { days, observed, total: observed && units(total) ? total : null };
}

export function buildDemandSeries(dataset: DemandDataset, filters: DemandFilters) {
  const products = new Set(filterDemandProducts(dataset.products, filters).map(({ id }) => id));
  const rows: ForecastPoint[] = [];
  const source = dates(dataset.sales?.period);
  const requested = dates(filters.period);
  const horizon = dates(dataset.forecast?.horizon);
  const generated = dataset.forecast ? utcDay(dataset.forecast.generatedOn) : NaN;
  // The forecast run owns its boundary even when the user narrows sales history.
  const forecastStart = dataset.forecast && horizon && generated <= horizon.start && (!source || horizon.start > source.end)
    ? horizon.start : undefined;

  if (dataset.sales && source && requested && products.size) {
    const start = Math.max(source.start, requested.start);
    const end = Math.min(source.end, requested.end);
    const byDay = indexByDay(dataset.sales.observations, products, { start, end });
    for (let timestamp = start; timestamp <= end; timestamp += day) {
      rows.push({ timestamp, actual: aggregate(byDay.get(timestamp), products.size, (row) =>
        Number.isSafeInteger(row.unitsSold) ? row.unitsSold : null) });
    }
  }

  if (dataset.forecast && horizon && forecastStart !== undefined && products.size) {
    const byDay = indexByDay(dataset.forecast.observations, products, horizon);
    for (let timestamp = forecastStart; timestamp <= horizon.end; timestamp += day) {
      const readings = byDay.get(timestamp);
      const predicted = aggregate(readings, products.size, (row) => row.units);
      // Per-product bounds cannot establish a combined interval.
      const bounds = products.size === 1 ? readings?.values().next().value?.bounds : undefined;
      const interval = bounds && units(predicted) && units(bounds.lower) && units(bounds.upper)
        && bounds.lower <= predicted && predicted <= bounds.upper ? [bounds.lower, bounds.upper] as const : undefined;
      rows.push({ timestamp, predicted, interval });
    }
  }

  return { points: rows, sales: summarize(rows, "actual"), forecast: summarize(rows, "predicted"), forecastStart };
}
