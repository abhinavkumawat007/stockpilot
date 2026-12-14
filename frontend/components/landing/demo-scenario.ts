import type { ForecastPoint } from "../charts/advanced-types";

export const inventory = { onHand: 120, safetyStock: 48, incoming: 0 } as const;
export const defaults = { change: 0, leadTime: 7 };

// Illustrative daily units for January 1–28, 2026 UTC. No model or account data.
const history = [7, 10, 9, 14, 12, 18, 13, 10, 13, 11, 16, 14, 21, 15];
const baseline = [12, 14, 11, 13, 17, 19, 14, 12, 15, 13, 18, 16, 22, 17];

export function prepareScenario(change: number) {
  if (!Number.isInteger(change) || change < -30 || change > 50) {
    throw new RangeError("Demand change must be a whole percentage from -30 to 50.");
  }
  const adjusted = baseline.map((units) => units * (100 + change));
  const points: ForecastPoint[] = [
    ...history.map((actual, index) => ({ timestamp: Date.UTC(2026, 0, index + 1), actual })),
    ...adjusted.map((value, index) => ({
      timestamp: Date.UTC(2026, 0, history.length + index + 1),
      predicted: value / 100,
    })),
  ];
  function totals(leadTime: number) {
    if (!Number.isInteger(leadTime) || leadTime < 2 || leadTime > baseline.length) {
      throw new RangeError("Lead time must be a whole number of days from 2 to 14.");
    }
    // Sum in hundredths of a unit so fractional daily demand stays exact.
    const total = adjusted.slice(0, leadTime).reduce((sum, value) => sum + value, 0);
    return {
      demand: total / 100,
      reorder: Math.max(0, total + (inventory.safetyStock - inventory.onHand) * 100) / 100,
    };
  }

  return { points, totals };
}

export function calculateScenario(change: number, leadTime: number) {
  const { points, totals } = prepareScenario(change);
  return { points, ...totals(leadTime) };
}
