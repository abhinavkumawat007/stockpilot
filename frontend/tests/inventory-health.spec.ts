import { expect, test } from "@playwright/test";
import { classifyStock, stockShare, summarizeInventory, summarizeRisk, type StockReading } from "../lib/inventory-health";

test("inventory health classifies the threshold boundary, unknowns and duplicate readings", () => {
  expect(classifyStock({ onHand: 10, reorderThreshold: 10 })).toBe("low");
  expect(classifyStock({ onHand: 11, reorderThreshold: 10 })).toBe("healthy");
  expect(classifyStock({ onHand: 0, reorderThreshold: null })).toBe("out");
  for (const onHand of [null, NaN, -1, Infinity]) expect(classifyStock({ onHand, reorderThreshold: 1 })).toBe("unknown");
  expect(classifyStock({ onHand: 2, reorderThreshold: null })).toBe("unknown");
  const readings: StockReading[] = [
    { id: "a", categoryId: "tools", onHand: 0, reorderThreshold: null },
    { id: "b", categoryId: "tools", onHand: 3, reorderThreshold: 4 },
    { id: "b", categoryId: "tools", onHand: 7, reorderThreshold: 4 },
  ];
  expect(summarizeInventory(readings)).toEqual({ total: 2, counts: { healthy: 0, low: 0, out: 1, unknown: 1 } });
  expect(summarizeInventory([]).total).toBe(0);
  expect(stockShare(0, 0)).toBeNull();
  expect(stockShare(0, 5)).toBe(0);
  expect(stockShare(1, 4)).toBe(.25);
  expect(stockShare(5, 4)).toBeNull();
});

test("inventory risk distinguishes assessed zero from missing coverage", () => {
  const result = summarizeRisk([
    { id: "a", categoryId: "tools" }, { id: "b", categoryId: "storage" }, { id: "c", categoryId: "tools" },
  ], [{ id: "tools", name: "Tools" }, { id: "storage", name: "Storage" }], {
    assessedOn: "2026-11-30", horizonDays: 14, assessments: [
      { productId: "a", status: "assessed", level: "low", evidence: [] },
      { productId: "b", status: "unassessed", reason: "Lead time missing" },
      { productId: "c", status: "assessed", level: "high", evidence: [] },
      { productId: "c", status: "assessed", level: "high", evidence: [] },
      { productId: "unknown", status: "assessed", level: "high", evidence: [] },
    ],
  });
  expect(result).toEqual({
    total: 3, assessed: 1,
    categories: [
      { label: "Tools", total: 2, assessed: 1, high: 0 },
      { label: "Storage", total: 1, assessed: 0, high: 0 },
    ],
  });
});
