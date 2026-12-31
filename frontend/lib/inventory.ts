export const productInUse = "Protected records prevent deletion. Archive this product instead.";
export type ProductDeletion = { outcome: "permanent" | "logical"; ledger_retained: boolean };
export function isProductDeletion(value: unknown): value is ProductDeletion {
  return object(value) && typeof value.ledger_retained === "boolean"
    && (value.outcome === "logical" || (value.outcome === "permanent" && !value.ledger_retained));
}

export type Workspace = { id: string; created_at: string };
export type Category = Workspace & { name: string; description: string | null; updated_at: string };
export type Product = Category & {
  sku: string; category_id: string; category_name: string; base_unit: string;
  currency: string | null; unit_cost: string | null; reorder_threshold: number | null;
  is_active: boolean; on_hand: number | null;
};
export type CategoryInput = Pick<Category, "name" | "description">;
export type ProductInput = Pick<Product, "category_id" | "sku" | "name" | "description" |
  "base_unit" | "unit_cost" | "currency" | "reorder_threshold">;
export type Page<T> = { items: T[]; page: number; page_size: number; total: number };

function object(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
const nullableText = (value: unknown) => value === null || typeof value === "string";
const count = (value: unknown) => typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
export const isId = (value: string) => /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value);
export function isWorkspace(value: unknown): value is Workspace {
  return object(value) && typeof value.id === "string" && isId(value.id) && typeof value.created_at === "string";
}
export function isCategory(value: unknown): value is Category {
  return object(value) && typeof value.name === "string" && nullableText(value.description)
    && typeof value.updated_at === "string" && isWorkspace(value);
}
export function isProduct(value: unknown): value is Product {
  return object(value) && typeof value.sku === "string" && typeof value.category_id === "string"
    && typeof value.category_name === "string" && typeof value.base_unit === "string"
    && nullableText(value.currency) && nullableText(value.unit_cost)
    && (value.on_hand === null || count(value.on_hand)) && (value.reorder_threshold === null || count(value.reorder_threshold))
    && typeof value.is_active === "boolean" && isCategory(value);
}
export const isPage = <T>(isItem: (value: unknown) => value is T) => (value: unknown): value is Page<T> =>
  object(value) && Array.isArray(value.items) && value.items.every(isItem) &&
  count(value.page) && count(value.page_size) && count(value.total);
export const isEmpty = (value: unknown): value is null => value === null;

export const movementLabels = { opened: "Opening stock", received: "Received", shipped: "Shipped", adjusted: "Adjusted" } as const;
export type MovementType = keyof typeof movementLabels;
export type Movement = {
  id: string;
  product_id: string;
  movement_type: MovementType;
  quantity_delta: number;
  on_hand_after: number | null;
  transaction_reference: string | null;
  reason: string | null;
  actor_subject: string | null;
  occurred_at: string;
  created_at: string;
};
export type MovementHistoryItem = Movement & { product_name: string; sku: string; base_unit: string };
export type PostedMovement = Movement & { on_hand_after: number };
export type MovementInput = {
  idempotency_key: string;
  base_unit: string;
  transaction_reference: string | null;
  reason: string | null;
} & ({ quantity: number } | { movement_type: Exclude<MovementType, "opened">; quantity_delta: number });

export function isMovement(value: unknown): value is Movement {
  return object(value) && typeof value.id === "string" && isId(value.id)
    && typeof value.product_id === "string" && isId(value.product_id)
    && typeof value.movement_type === "string" && Object.hasOwn(movementLabels, value.movement_type)
    && Number.isSafeInteger(value.quantity_delta) && (value.on_hand_after === null || count(value.on_hand_after))
    && nullableText(value.transaction_reference) && nullableText(value.reason) && nullableText(value.actor_subject)
    && typeof value.occurred_at === "string" && typeof value.created_at === "string";
}

export function isMovementHistoryItem(value: unknown): value is MovementHistoryItem {
  return object(value) && typeof value.product_name === "string" && typeof value.sku === "string"
    && typeof value.base_unit === "string" && isMovement(value);
}
export function isPostedMovement(value: unknown): value is PostedMovement {
  return isMovement(value) && value.on_hand_after !== null;
}
