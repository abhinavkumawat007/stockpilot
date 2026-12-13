import { expect, test } from "@playwright/test";
import { calculateScenario, defaults, inventory } from "../components/landing/demo-scenario";

test("the default illustration separates historical and future daily units at January 15 UTC", () => {
  const { points, demand, reorder } = calculateScenario(defaults.change, defaults.leadTime);
  expect(inventory).toEqual({ onHand: 120, safetyStock: 48, incoming: 0 });
  expect(points).toHaveLength(28);
  expect(points[13]).toEqual({ timestamp: Date.UTC(2026, 0, 14), actual: 15 });
  expect(points[14]).toEqual({ timestamp: Date.UTC(2026, 0, 15), predicted: 12 });
  expect({ demand, reorder }).toEqual({ demand: 100, reorder: 28 });
});

test("only future units scale, and only the selected days count toward replenishment", () => {
  const base = calculateScenario(0, 7);
  const changed = calculateScenario(17, 8);
  expect(changed.points.slice(0, 14)).toEqual(base.points.slice(0, 14));
  expect(changed.points[14].predicted).toBe(14.04);
  expect(changed.points[27].predicted).toBe(19.89);
  expect(changed.points).toEqual(calculateScenario(17, 2).points);
  expect(changed.demand).toBe(131.04);
  expect(changed.reorder).toBe(59.04);
});

test("the order has a zero floor and accepts both slider limits", () => {
  expect(calculateScenario(-30, 2)).toMatchObject({ demand: 18.2, reorder: 0 });
  expect(calculateScenario(-28, 7)).toMatchObject({ demand: 72, reorder: 0 });
  expect(calculateScenario(50, 14)).toMatchObject({ demand: 319.5, reorder: 247.5 });
});

test("out-of-range and non-integer scenario inputs are invalid", () => {
  for (const change of [-31, 51, 1.5, NaN]) expect(() => calculateScenario(change, 7)).toThrow(RangeError);
  for (const days of [1, 15, 2.5, NaN]) expect(() => calculateScenario(0, days)).toThrow(RangeError);
});
