import { expect, test } from "@playwright/test";
import { compareMetricCounts, formatMetricCount, formatMetricDate, formatMetricPercent } from "../lib/dashboard-metrics";

test("metric formatting preserves zero, precision and large counts", () => {
  expect(formatMetricCount(0)).toBe("0");
  expect(formatMetricCount(null)).toBe("—");
  expect(formatMetricCount(-1)).toBe("—");
  expect(formatMetricCount(Infinity)).toBe("—");
  expect(formatMetricCount(1.25)).toBe("—");
  expect(formatMetricCount(Number.MAX_SAFE_INTEGER + 1)).toBe("—");
  expect(formatMetricCount(118_460)).toBe("118,460");
  expect(formatMetricCount(118_460, true)).toBe("118.5K");
  expect(formatMetricPercent(.001)).toBe("<0.01%");
  expect(formatMetricPercent(-.001)).toBe("<0.01%");
  expect(formatMetricPercent(0)).toBe("0%");
  expect(formatMetricPercent(14_800, true)).toBe("+14.8K%");
});

test("period comparisons never divide by zero or replace missing observations", () => {
  expect(compareMetricCounts(0, 4)).toEqual({ kind: "percent", percent: -100, direction: "down" });
  expect(compareMetricCounts(6, 4)).toEqual({ kind: "percent", percent: 50, direction: "up" });
  expect(compareMetricCounts(4, 4)).toEqual({ kind: "percent", percent: 0, direction: "flat" });
  expect(compareMetricCounts(4, 0)).toEqual({ kind: "zero-baseline" });
  expect(compareMetricCounts(0, 0)).toEqual({ kind: "zero-baseline" });
  expect(compareMetricCounts(4)).toEqual({ kind: "missing" });
  expect(compareMetricCounts(null, 0)).toEqual({ kind: "missing" });
  expect(compareMetricCounts(0, NaN)).toEqual({ kind: "missing" });
});

test("metric snapshot dates are UTC calendar dates", () => {
  expect(formatMetricDate("2026-10-31")).toBe("Oct 31");
  expect(formatMetricDate("2024-02-29")).toBe("Feb 29");
  expect(formatMetricDate("2026-02-29")).toBeNull();
  expect(formatMetricDate("0000-02-29")).toBeNull();
  expect(formatMetricDate("2026-11-30T00:00Z")).toBeNull();
});
