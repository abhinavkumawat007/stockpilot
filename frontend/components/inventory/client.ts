import {
  isCategory, isEmpty, isPostedMovement, isMovementHistoryItem, isPage, isProduct, isProductDeletion, isWorkspace,
  type CategoryInput, type MovementInput, type ProductInput,
} from "@/lib/inventory";

export class InventoryApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
    readonly canArchive?: boolean,
  ) { super(message); }
}

export async function request<T>(path: string, valid: (data: unknown) => data is T, options?: RequestInit): Promise<T> {
  const response = await fetch("/api/inventory/" + path, { cache: "no-store", ...options });
  options?.signal?.throwIfAborted();
  if (response.status === 401) {
    // A full navigation discards the previous session's client-side route cache.
    window.location.replace(new URL("/login?error=auth", window.location.origin));
    throw new InventoryApiError("Sign in again to continue.", response.status);
  }
  const data: unknown = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    const record = data && typeof data === "object" ? data as Record<string, unknown> : null;
    const detail = record && typeof record.detail === "string"
      ? record.detail : "The inventory service could not complete this request.";
    const code = record && typeof record.code === "string" ? record.code : undefined;
    const canArchive = record && typeof record.can_archive === "boolean" ? record.can_archive : undefined;
    throw new InventoryApiError(detail, response.status, code, canArchive);
  }
  if (!valid(data)) throw new InventoryApiError("The inventory service returned an unexpected response.", 502);
  return data;
}

const json = (method: "POST" | "PATCH", payload?: ProductInput | CategoryInput | MovementInput): RequestInit =>
  payload ? { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) } : { method };
export const productPage = isPage(isProduct);
export const categoryPage = isPage(isCategory);
const movementPage = isPage(isMovementHistoryItem);

export const catalog = {
  workspace: (signal: AbortSignal) => request("workspace", isWorkspace, { signal }),
  products: (query: string, signal: AbortSignal) => request("products?" + query, productPage, { signal }),
  categories: (query: string, signal: AbortSignal) => request("categories?" + query, categoryPage, { signal }),
  product: (id: string, signal: AbortSignal) => request("products/" + id, isProduct, { signal }),
  category: (id: string, signal: AbortSignal) => request("categories/" + id, isCategory, { signal }),
  saveProduct: (payload: ProductInput, id?: string) => request(id ? "products/" + id : "products",
    isProduct, json(id ? "PATCH" : "POST", payload)),
  saveCategory: (payload: CategoryInput, id?: string) => request(id ? "categories/" + id : "categories",
    isCategory, json(id ? "PATCH" : "POST", payload)),
  archive: (id: string, acknowledgeUnknownStock = false) => request(`products/${id}/archive`, isProduct, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ acknowledge_unknown_stock: acknowledgeUnknownStock }),
  }),
  restore: (id: string) => request(`products/${id}/restore`, isProduct, json("POST")),
  deleteCategory: (id: string) => request("categories/" + id, isEmpty, { method: "DELETE" }),
  deleteProduct: (id: string, sku: string, acknowledgeUnknownStock = false) => request("products/" + id, isProductDeletion, {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sku,
      scope: "product_only",
      acknowledge_unknown_stock: acknowledgeUnknownStock,
    }),
  }),
  postMovement: (id: string, payload: MovementInput) => request(
    `products/${id}/${"quantity" in payload ? "opening-stock" : "movements"}`, isPostedMovement, json("POST", payload),
  ),
  movements: (query: string, signal: AbortSignal, productId?: string) =>
    request((productId ? `products/${productId}/movements` : "movements") + "?" + query, movementPage, { signal }),
  movement: (id: string, signal: AbortSignal) => request("movements/" + id, isMovementHistoryItem, { signal }),
};

export async function categoryOptions(_key: string, signal: AbortSignal) {
  const first = await catalog.categories("page=1&page_size=100", signal);
  const categories = [...first.items];
  for (let page = 2; page <= Math.ceil(first.total / 100); page++) {
    categories.push(...(await catalog.categories(`page=${page}&page_size=100`, signal)).items);
  }
  return [...new Map(categories.map((item) => [item.id, item])).values()];
}

export const getWorkspace = (_key: string, signal: AbortSignal) => catalog.workspace(signal);
export const errorText = (error: unknown) => error instanceof Error && error.name !== "TypeError"
  ? error.message : "Couldn’t reach the inventory service. Try again.";
