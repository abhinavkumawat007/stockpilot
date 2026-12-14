import type { CategoryId, ProductId } from "./demand-analytics";

export type InventoryProduct = { id: ProductId; categoryId: CategoryId };
export type StockReading = InventoryProduct & { onHand: number | null; reorderThreshold: number | null };
export type StockBand = "healthy" | "low" | "out" | "unknown";

function validQuantity(value: number | null): value is number {
  return value !== null && Number.isFinite(value) && value >= 0;
}

export function classifyStock({ onHand, reorderThreshold }: Pick<StockReading, "onHand" | "reorderThreshold">): StockBand {
  if (!validQuantity(onHand)) return "unknown";
  if (onHand === 0) return "out";
  if (!validQuantity(reorderThreshold)) return "unknown";
  return onHand <= reorderThreshold ? "low" : "healthy";
}

export function summarizeInventory(readings: readonly StockReading[]) {
  const products = new Map<ProductId, StockBand>();
  for (const reading of readings) {
    products.set(reading.id, products.has(reading.id) ? "unknown" : classifyStock(reading));
  }
  const counts: Record<StockBand, number> = { healthy: 0, low: 0, out: 0, unknown: 0 };
  for (const band of products.values()) counts[band]++;
  return { total: products.size, counts };
}

export function stockShare(count: number, total: number) {
  return Number.isSafeInteger(count) && Number.isSafeInteger(total) && total > 0 && count >= 0 && count <= total
    ? count / total : null;
}

export type RiskLevel = "low" | "moderate" | "high";
export type RiskEvidence = {
  source: "demand-forecast" | "stock-balance" | "supplier-lead-time" | "inbound-orders";
  reference: string;
};
export type RiskAssessment =
  | { productId: ProductId; status: "assessed"; level: RiskLevel; evidence: readonly RiskEvidence[] }
  | { productId: ProductId; status: "unassessed"; reason: string };
export type RiskSnapshot = {
  /** ISO calendar date in UTC. All assessments use the same forward horizon. */
  assessedOn: string;
  horizonDays: number;
  assessments: readonly RiskAssessment[];
};
export type InventoryCategory = { id: CategoryId; name: string };

export function summarizeRisk(
  products: readonly InventoryProduct[], categories: readonly InventoryCategory[], snapshot: RiskSnapshot,
) {
  const active = new Map(products.map(({ id, categoryId }) => [id, categoryId]));
  const assessments = new Map<ProductId, RiskAssessment | null>();
  for (const assessment of snapshot.assessments) {
    assessments.set(assessment.productId, assessments.has(assessment.productId) ? null : assessment);
  }
  const names = new Map(categories.map(({ id, name }) => [id, name]));
  const groups = new Map<CategoryId, { label: string; total: number; assessed: number; high: number }>();
  let assessed = 0;
  for (const [id, categoryId] of active) {
    const entry = groups.get(categoryId) ?? { label: names.get(categoryId) ?? categoryId, total: 0, assessed: 0, high: 0 };
    const assessment = assessments.get(id);
    entry.total++;
    if (assessment?.status === "assessed") {
      entry.assessed++;
      assessed++;
      if (assessment.level === "high") entry.high++;
    }
    groups.set(categoryId, entry);
  }
  return { total: active.size, assessed, categories: [...groups.values()] };
}
