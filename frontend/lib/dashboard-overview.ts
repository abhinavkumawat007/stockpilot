import { isMetricCount } from "./dashboard-metrics";
import { isId, isWorkspace, movementLabels, type MovementType, type Workspace } from "./inventory";
import type { StockBand } from "./inventory-health";

export type Availability = "ready" | "partial" | "unavailable";
export type StockUnit = {
  base_unit: string;
  products: number;
  known_products: number;
  on_hand: string | null;
};
export type OverviewMovement = {
  id: string;
  product_id: string;
  product_name: string;
  sku: string;
  base_unit: string;
  movement_type: MovementType;
  quantity_delta: number;
  occurred_at: string;
  transaction_reference: string | null;
  reason: string | null;
  purchase_receipt_id: string | null;
  purchase_receipt_reference: string | null;
  purchase_order_reference: string | null;
};
export type DashboardOverview = {
  workspace: Workspace;
  snapshot_at: string;
  active_products: number;
  known_balances: number;
  missing_balances: number;
  stock_by_unit: StockUnit[];
  low_stock: number;
  open_orders: number;
  health: Record<StockBand, number>;
  recent_movements: OverviewMovement[];
  availability: Record<"products" | "stock" | "low_stock" | "open_orders" | "health" | "recent_activity", Availability>;
  historical_comparisons_available: false;
};

function object(raw: unknown): raw is Record<string, unknown> {
  return !!raw && typeof raw === "object" && !Array.isArray(raw);
}
const label = (raw: unknown): raw is string => typeof raw === "string";
const nullable = (raw: unknown) => raw === null || label(raw);
const count = (raw: unknown): raw is number => typeof raw === "number" && isMetricCount(raw);
const id = (raw: unknown) => label(raw) && isId(raw);
const timestamp = (raw: unknown) => label(raw) && raw.endsWith("Z") && Number.isFinite(Date.parse(raw));

function isStockUnit(raw: unknown): raw is StockUnit {
  return object(raw) && label(raw.base_unit) && count(raw.products) && raw.products > 0
    && count(raw.known_products) && raw.known_products <= raw.products
    && (raw.known_products === 0 ? raw.on_hand === null : label(raw.on_hand) && /^\d+$/.test(raw.on_hand));
}

function isMovement(raw: unknown): raw is OverviewMovement {
  return object(raw) && id(raw.id) && id(raw.product_id)
    && [raw.product_name, raw.sku, raw.base_unit].every(label)
    && label(raw.movement_type) && Object.hasOwn(movementLabels, raw.movement_type)
    && Number.isSafeInteger(raw.quantity_delta) && timestamp(raw.occurred_at)
    && [raw.transaction_reference, raw.reason, raw.purchase_receipt_reference, raw.purchase_order_reference].every(nullable)
    && (raw.purchase_receipt_id === null || id(raw.purchase_receipt_id));
}

export function coverageAvailability(known: number, total: number): Availability {
  return known === total ? "ready" : known > 0 ? "partial" : "unavailable";
}

export function isDashboardOverview(raw: unknown): raw is DashboardOverview {
  if (!object(raw) || !isWorkspace(raw.workspace) || !timestamp(raw.snapshot_at)
    || !count(raw.active_products) || !count(raw.known_balances) || !count(raw.missing_balances)
    || !count(raw.low_stock) || !count(raw.open_orders) || raw.historical_comparisons_available !== false
    || !object(raw.health) || !object(raw.availability)
    || !Array.isArray(raw.stock_by_unit) || !raw.stock_by_unit.every(isStockUnit)
    || !Array.isArray(raw.recent_movements) || raw.recent_movements.length > 5 || !raw.recent_movements.every(isMovement)) return false;
  const { healthy, low, out, unknown } = raw.health;
  if (!count(healthy) || !count(low) || !count(out) || !count(unknown)) return false;
  const total = raw.active_products;
  const units: StockUnit[] = raw.stock_by_unit;
  const sum = (field: "products" | "known_products") => units.reduce((acc, row) => acc + row[field], 0);
  return healthy + low + out + unknown === total && raw.low_stock === low
    && raw.known_balances + raw.missing_balances === total
    && healthy + low + out <= raw.known_balances
    && sum("products") === total && sum("known_products") === raw.known_balances
    && new Set(units.map((row) => row.base_unit)).size === units.length
    && raw.availability.products === "ready" && raw.availability.open_orders === "ready"
    && raw.availability.health === "ready" && raw.availability.recent_activity === "ready"
    && raw.availability.stock === coverageAvailability(raw.known_balances, total)
    && raw.availability.low_stock === coverageAvailability(total - unknown, total);
}
