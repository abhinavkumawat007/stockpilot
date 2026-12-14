import { isEmpty, isPage } from "@/lib/inventory";
import {
  isAssociation, isOrder, isOrderSummary, isReceipt, isSupplier,
  type DraftInput, type ReceiptInput, type SupplierInput, type Terms,
} from "@/lib/purchasing";
import { catalog, request } from "@/components/inventory/client";

const json = (method: "POST" | "PATCH", data: object): RequestInit =>
  ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
const supplierPage = isPage(isSupplier);
const orderPage = isPage(isOrderSummary);
const associationPage = isPage(isAssociation);
const receiptPage = isPage(isReceipt);

export const purchasing = {
  suppliers: (query: string, signal: AbortSignal) => request("suppliers?" + query, supplierPage, { signal }),
  supplier: (id: string, signal: AbortSignal) => request("suppliers/" + id, isSupplier, { signal }),
  saveSupplier: (data: SupplierInput, id?: string) =>
    request(id ? "suppliers/" + id : "suppliers", isSupplier, json(id ? "PATCH" : "POST", data)),
  supplierStatus: (id: string, restore: boolean) =>
    request(`suppliers/${id}/${restore ? "restore" : "archive"}`, isSupplier, { method: "POST" }),
  associations: (id: string, query: string, signal: AbortSignal) =>
    request(`suppliers/${id}/products?${query}`, associationPage, { signal }),
  saveTerms: (id: string, productId: string, data: Terms) =>
    request(`suppliers/${id}/products/${productId}`, isAssociation, json("PATCH", data)),
  deleteTerms: (id: string, productId: string) =>
    request(`suppliers/${id}/products/${productId}`, isEmpty, { method: "DELETE" }),
  orders: (query: string, signal: AbortSignal) => request("purchase-orders?" + query, orderPage, { signal }),
  order: (id: string, signal: AbortSignal) => request("purchase-orders/" + id, isOrder, { signal }),
  saveOrder: (data: DraftInput, id?: string) =>
    request(id ? "purchase-orders/" + id : "purchase-orders", isOrder, json(id ? "PATCH" : "POST", data)),
  changeOrder: (id: string, action: "submit" | "cancel") =>
    request(`purchase-orders/${id}/${action}`, isOrder, { method: "POST" }),
  receipts: (id: string, query: string, signal: AbortSignal) =>
    request(`purchase-orders/${id}/receipts?${query}`, receiptPage, { signal }),
  receive: (id: string, data: ReceiptInput) =>
    request(`purchase-orders/${id}/receipts`, isReceipt, json("POST", data)),
};

async function readOptions<T extends { id: string }>(
  load: (query: string, signal: AbortSignal) => Promise<{ items: T[]; total: number }>, signal: AbortSignal,
) {
  const query = "status=active&page_size=100&page=";
  const first = await load(query + 1, signal);
  const options = new Map(first.items.map((item) => [item.id, item]));
  for (let page = 2; page <= Math.ceil(first.total / 100); page++) {
    const result = await load(query + page, signal);
    for (const item of result.items) options.set(item.id, item);
  }
  return [...options.values()];
}

export const productOptions = (_key: string, signal: AbortSignal) => readOptions(catalog.products, signal);
export const supplierOptions = (_key: string, signal: AbortSignal) => readOptions(purchasing.suppliers, signal);
