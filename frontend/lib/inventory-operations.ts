import type { ProductId } from "./demand-analytics";

export type OperationProduct = { id: ProductId; name: string; sku: string };

export type ReplenishmentRecommendation = {
  id: string;
  product: OperationProduct & { category: string };
  suggestedUnits: number;
  priority: "high" | "medium" | "low";
  /** ISO 8601 timestamp with an explicit UTC offset. */
  assessedAt: string;
  reason: string;
  method: { name: string; version?: string };
  inputs: {
    onHand: number | null;
    leadTimeDays: number | null;
    expectedLeadTimeDemand: number | null;
    safetyStock: number | null;
    incomingUnits: number | null;
  };
  evidence: readonly { source: string; detail: string }[];
};

export type ReplenishmentState =
  | { status: "ready"; recommendations: readonly ReplenishmentRecommendation[] }
  | { status: "loading" | "unavailable" | "error" };

export const movementLabels = { received: "Received", shipped: "Shipped", adjusted: "Adjusted" } as const;
export type MovementType = keyof typeof movementLabels;

export type StockMovement = {
  id: string;
  product: OperationProduct;
  type: MovementType;
  /** Signed change in base units. Receipts add stock, shipments remove it, and adjustments can do either. */
  quantity: number;
  /** ISO 8601 timestamp with an explicit UTC offset. */
  occurredAt: string;
  transactionReference?: string;
};
