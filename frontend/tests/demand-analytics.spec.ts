import { expect, test } from "@playwright/test";
import { buildDemandSeries, type DemandDataset } from "../lib/demand-analytics";

const filters = { period: { start: "2026-11-01", end: "2026-11-03" } };
const dataset: DemandDataset = {
  products: [
    { id: "a", name: "Product A", categoryId: "tools" },
    { id: "b", name: "Product B", categoryId: "lighting" },
  ],
  sales: {
    period: { start: "2026-11-01", end: "2026-11-03" },
    observations: [
      { productId: "a", date: "2026-11-01", unitsSold: 0 },
      { productId: "b", date: "2026-11-01", unitsSold: 5 },
      { productId: "a", date: "2026-11-02", unitsSold: 10 },
      { productId: "b", date: "2026-11-02", unitsSold: null },
      { productId: "a", date: "2026-11-02", unitsSold: 10 },
      { productId: "a", date: "2026-11-03", unitsSold: 9 },
      { productId: "b", date: "2026-11-03", unitsSold: 11 },
      { productId: "a", date: "2026-11-31", unitsSold: 100 },
    ],
  },
  forecast: {
    generatedOn: "2026-11-03",
    horizon: { start: "2026-11-05", end: "2026-11-07" },
    target: "unit-sales",
    observations: [
      { productId: "a", date: "2026-11-05", units: 4.5, bounds: { lower: 1, upper: 8 } },
      { productId: "b", date: "2026-11-05", units: 2 },
      { productId: "a", date: "2026-11-06", units: 0, bounds: { lower: 0, upper: 1 } },
      { productId: "b", date: "2026-11-06", units: 0 },
      { productId: "a", date: "2026-11-07", units: 3, bounds: { lower: 4, upper: 7 } },
    ],
  },
};

test("demand aggregation keeps zeros and rejects duplicate, invalid and incomplete observations", () => {
  const all = buildDemandSeries(dataset, filters);
  expect(all.points.slice(0, 3).map(({ actual }) => actual)).toEqual([5, null, 20]);
  expect(all.sales).toEqual({ total: 25, days: 3, observed: 2 });
  expect(all.forecast).toEqual({ total: 6.5, days: 3, observed: 2 });
  expect(all.points.slice(3).map(({ predicted }) => predicted)).toEqual([6.5, 0, null]);
  expect(all.points.every(({ interval }) => !interval)).toBe(true);
  const product = buildDemandSeries(dataset, { ...filters, categoryId: "tools", productId: "a" });
  expect(product.points.slice(0, 3).map(({ actual }) => actual)).toEqual([0, null, 9]);
  expect(product.points.slice(3).map(({ interval }) => interval)).toEqual([[1, 8], [0, 1], undefined]);
  expect(buildDemandSeries(dataset, { ...filters, categoryId: "tools", productId: "b" }).points).toEqual([]);
});

test("demand windows leave the forecast horizon fixed and handle standalone series", () => {
  const recent = buildDemandSeries(dataset, { period: { start: "2026-11-03", end: "2026-11-03" } });
  expect(recent.sales).toEqual({ total: 20, days: 1, observed: 1 });
  expect(recent.forecastStart).toBe(Date.UTC(2026, 10, 5));
  expect(recent.points[1]).toMatchObject({ timestamp: recent.forecastStart, predicted: 6.5 });
  expect(recent.points[1]).not.toHaveProperty("actual");
  for (const period of [{ start: "2026-11-07", end: "2026-11-10" }, { start: "2026-11-03", end: "2026-11-01" },
    { start: "2026-11-31", end: "2026-12-01" }]) {
    const outside = buildDemandSeries(dataset, { period });
    expect(outside.sales).toEqual({ total: null, days: 0, observed: 0 });
    expect(outside.forecast).toEqual(recent.forecast);
  }
  expect(buildDemandSeries({ ...dataset, forecast: undefined }, filters).points).toHaveLength(3);
  expect(buildDemandSeries({ ...dataset, sales: undefined }, filters).points).toHaveLength(3);
});

test("demand forecast rejects an overlapping horizon or a run generated after the start", () => {
  const forecast = dataset.forecast!;
  for (const invalid of [
    { ...forecast, horizon: { start: "2026-11-02", end: "2026-11-07" } },
    { ...forecast, generatedOn: "2026-11-06" },
    { ...forecast, generatedOn: "2026-11-31" },
  ]) {
    const result = buildDemandSeries({ ...dataset, forecast: invalid }, filters);
    expect(result.forecastStart).toBeUndefined();
    expect(result.forecast.total).toBeNull();
    expect(result.sales.total).toBe(25);
  }
});
