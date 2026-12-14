import {
  isCategory, isEmpty, isPostedMovement, isMovementHistoryItem, isPage, isProduct, isWorkspace,
  type CategoryInput, type MovementInput, type ProductInput,
} from "@/lib/inventory";

export class InventoryApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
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
    throw new InventoryApiError(data && typeof data === "object" && "detail" in data && typeof data.detail === "string"
      ? data.detail : "The inventory service could not complete this request.", response.status);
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
  archive: (id: string) => request(`products/${id}/archive`, isProduct, json("POST")),
  restore: (id: string) => request(`products/${id}/restore`, isProduct, json("POST")),
  deleteCategory: (id: string) => request("categories/" + id, isEmpty, { method: "DELETE" }),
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
