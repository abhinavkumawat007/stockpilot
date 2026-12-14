import { isId } from "./inventory";

export type SupplierInput = {
  name: string; contact_name: string | null; email: string | null; phone: string | null;
  address: string | null; notes: string | null;
};
export type Supplier = SupplierInput & { id: string; is_active: boolean; created_at: string; updated_at: string };
export type Terms = {
  supplier_reference: string | null; lead_time_days: number | null; minimum_order_quantity: number;
  unit_cost: string | null; currency: string | null;
};
export type Association = Terms & { product_id: string; product_name: string; sku: string; base_unit: string };

export const orderStatuses = {
  draft: "Draft", ordered: "Ordered", partially_received: "Partially received", received: "Received", cancelled: "Cancelled",
} as const;
export type OrderStatus = keyof typeof orderStatuses;
export type DraftInput = {
  supplier_id: string; reference: string; currency: string; order_date: string;
  expected_delivery_date: string | null; notes: string | null;
  items: { product_id: string; ordered_quantity: number; unit_cost: string }[];
};
export type OrderSummary = Omit<DraftInput, "items" | "notes"> & {
  id: string; supplier_name: string; status: OrderStatus; total_cost: string; created_at: string; updated_at: string;
};
export type OrderLine = DraftInput["items"][number] & {
  id: string; product_name: string; sku: string; base_unit: string; received_quantity: number;
  cancelled_quantity: number; outstanding_quantity: number; line_total: string;
};
export type Order = OrderSummary & {
  notes: string | null; items: OrderLine[]; actor_subject: string;
  submitted_at: string | null; submitted_by: string | null; cancelled_at: string | null; cancelled_by: string | null;
};
export type ReceiptInput = {
  idempotency_key: string; reference: string | null; notes: string | null;
  items: { order_item_id: string; quantity: number }[];
};
export type Receipt = Omit<ReceiptInput, "idempotency_key" | "items"> & {
  id: string; order_id: string; created_at: string; actor_subject: string;
  order_status_after: "partially_received" | "received";
  items: (ReceiptInput["items"][number] & { product_id: string; movement_id: string })[];
};

type Dict = Record<string, unknown>;
const record = (raw: unknown): raw is Dict => !!raw && typeof raw === "object" && !Array.isArray(raw);
const label = (value: unknown): value is string => typeof value === "string";
const nullable = (value: unknown) => value === null || label(value);
const uuid = (value: unknown) => label(value) && isId(value);
const units = (value: unknown) => typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
const cost = (value: unknown) => label(value) && /^\d+(\.\d{1,4})?$/.test(value);

export function isSupplier(data: unknown): data is Supplier {
  return record(data) && uuid(data.id) && label(data.name) && typeof data.is_active === "boolean" &&
    label(data.created_at) && label(data.updated_at) &&
    [data.contact_name, data.email, data.phone, data.address, data.notes].every(nullable);
}
export function isAssociation(data: unknown): data is Association {
  return record(data) && uuid(data.product_id) && [data.product_name, data.sku, data.base_unit].every(label) &&
    nullable(data.supplier_reference) && (data.lead_time_days === null || units(data.lead_time_days)) &&
    units(data.minimum_order_quantity) &&
    (data.unit_cost === null && data.currency === null || cost(data.unit_cost) && label(data.currency));
}
export function isOrderSummary(data: unknown): data is OrderSummary {
  return record(data) && uuid(data.id) && uuid(data.supplier_id) &&
    [data.supplier_name, data.reference, data.currency, data.order_date, data.created_at, data.updated_at].every(label) &&
    label(data.status) && Object.hasOwn(orderStatuses, data.status) && nullable(data.expected_delivery_date) && cost(data.total_cost);
}
function isLine(data: unknown): data is OrderLine {
  return record(data) && uuid(data.id) && uuid(data.product_id) && [data.product_name, data.sku, data.base_unit].every(label) &&
    [data.ordered_quantity, data.received_quantity, data.cancelled_quantity, data.outstanding_quantity].every(units) &&
    cost(data.unit_cost) && cost(data.line_total);
}
export function isOrder(data: unknown): data is Order {
  return record(data) && [data.notes, data.submitted_at, data.submitted_by, data.cancelled_at, data.cancelled_by].every(nullable) &&
    uuid(data.actor_subject) && Array.isArray(data.items) && data.items.every(isLine) && isOrderSummary(data);
}
export function isReceipt(data: unknown): data is Receipt {
  return record(data) && uuid(data.id) && uuid(data.order_id) && uuid(data.actor_subject) && label(data.created_at) &&
    nullable(data.reference) && nullable(data.notes) && ["partially_received", "received"].includes(String(data.order_status_after)) &&
    Array.isArray(data.items) && data.items.every((line: unknown) => record(line) && uuid(line.order_item_id) &&
      uuid(line.product_id) && uuid(line.movement_id) && units(line.quantity));
}

export function wholeUnits(raw: string, min = 1) {
  if (!/^\d{1,16}$/.test(raw)) return null;
  const value = Number(raw);
  return Number.isSafeInteger(value) && value >= min ? value : null;
}

export const validUnitCost = (raw: string) => /^\d{1,14}(\.\d{1,4})?$/.test(raw);
export function draftTotal(lines: { quantity: string; price: string }[]) {
  let ticks = BigInt(0);
  for (const { quantity, price } of lines) {
    const units = wholeUnits(quantity);
    if (units === null || !validUnitCost(price)) return null;
    const [whole, fractional = ""] = price.split(".");
    ticks += BigInt(whole + fractional.padEnd(4, "0")) * BigInt(units);
  }
  const decimal = ticks.toString().padStart(5, "0");
  return decimal.slice(0, -4) + "." + decimal.slice(-4);
}
