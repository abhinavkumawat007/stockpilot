import { productInUse } from "@/lib/inventory";
import { parseOrigin } from "@/lib/origin";

export type ApiRequestOptions = {
  timeoutMs?: number;
  signal?: AbortSignal;
  accessToken?: string;
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  jsonBody?: string;
};

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
    readonly canArchive?: boolean,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const base = parseOrigin(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000");

export async function apiRequest<T>(
  path: `/api/v1/${string}`,
  validate: (data: unknown) => data is T,
  { timeoutMs = 8000, signal, accessToken, method = "GET", jsonBody }: ApiRequestOptions = {},
): Promise<T> {
  if (!base) throw new ApiError("Check NEXT_PUBLIC_API_URL.", 0);
  const timeout = AbortSignal.timeout(timeoutMs);
  try {
    const response = await fetch(base.origin + path, {
      method,
      body: jsonBody,
      cache: "no-store",
      redirect: "error",
      signal: signal ? AbortSignal.any([timeout, signal]) : timeout,
      headers: {
        Accept: "application/json",
        ...(jsonBody !== undefined && { "Content-Type": "application/json" }),
        ...(accessToken && { Authorization: `Bearer ${accessToken}` }),
      },
    });
    if (!response.ok) {
      const error: unknown = await response.json().catch(() => null);
      const record = error && typeof error === "object" ? error as Record<string, unknown> : null;
      const detail = record && typeof record.detail === "string"
        && catalogErrors.has(record.detail) ? record.detail : "API request failed.";
      const code = record && typeof record.code === "string" ? record.code : undefined;
      const canArchive = record && typeof record.can_archive === "boolean" ? record.can_archive : undefined;
      throw new ApiError(detail, response.status, code, canArchive);
    }
    const data: unknown = response.status === 204 ? null : await response.json();
    if (!validate(data)) throw new ApiError("Unexpected API response.", response.status);
    return data;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (timeout.aborted) throw new ApiError("API request timed out.", 0);
    if (signal?.aborted) throw new ApiError("API request cancelled.", 0);
    throw new ApiError("Couldn’t reach the API.", 0);
  }
}

const catalogErrors = new Set([
  productInUse,
  "SKU does not match. Refresh the product before deleting.",
  "Resolve pending purchase orders before deleting this product.",
  "Resolve pending purchase orders before archiving this product.",
  "Cannot delete a product with positive stock. Reconcile inventory to zero first.",
  "Reconcile stock to zero before archiving this product.",
  "Inventory balance is unknown. Confirm unknown stock or initialize stock before deleting.",
  "Inventory balance is unknown. Confirm unknown stock or initialize stock before archiving.",
  "Remove supplier links before deleting this product.",
  "Deleted products cannot be used for purchasing or receiving.",
  "Planning evidence changed. Refresh the baseline.", "Choose a scheduled delivery in the forecast window.",
  "Check the hypothetical order against the approved terms.",
  "Explicit approval is required.", "Check product status and base unit.",
  "Link this supplier to the product first.", "Configure the supplier lead time first.",
  "Supplier terms changed. Review them again.", "Policy changed. Reload before approving.",
  "Base unit cannot change after sales are recorded.", "Forecast origin must be a completed UTC business date.",
  "This sales key was already used for a different observation.", "The product base unit changed. Reopen the sales form.",
  "Sales already exist for this date. Submit a correction.", "Sales history changed. Reopen the correction.",
  "CSV must contain valid UTF-8 text.", "CSV exceeds the 256 KiB limit.", "CSV exceeds the 500-row limit.",
  "CSV columns must match the sales template.", "CSV structure is invalid.", "CSV must contain at least one data row.",
  "Sales import not found.", "This import key was already used for a different CSV.",
  "Import preview changed. Preview the CSV again.", "Resolve all invalid or conflicting CSV rows before importing.",
  "Request is too large.", "Send JSON.",
  "A category with this name already exists.", "A product with this SKU already exists.",
  "Category is in use by a product.", "Base unit cannot change after inventory is recorded.",
  "Category not found.", "Product not found.",
  "Stock movement not found.", "This posting key was already used for a different movement.",
  "Archived products cannot receive stock movements.", "The product base unit changed. Reopen the stock form.",
  "Opening stock has already been established.", "Existing stock history needs reconciliation before opening stock.",
  "Initialize stock before recording a movement.", "Insufficient stock for this movement.",
  "This movement exceeds the maximum stock quantity.", "Occurrence time cannot be in the future.",
  "Identity verification is unavailable.",
  "Supplier not found.", "Purchase order not found.", "Purchase order item not found.",
  "Supplier product association not found.", "A supplier with this name already exists.",
  "A purchase order with this reference already exists.", "Only draft purchase orders can be changed or submitted.",
  "An order line is below the supplier minimum quantity.", "This purchase order has no outstanding quantities to cancel.",
  "This receipt key was already used for a different delivery.", "Only open, submitted orders can receive deliveries.",
  "Delivery exceeds the outstanding order quantity.", "Base unit cannot change after a purchase order records it.",
  "Archived suppliers cannot be used for new orders or terms.", "Archived products cannot be used for purchasing or receiving.",
]);

export function apiGet<T>(path: `/api/v1/${string}`, validate: (value: unknown) => value is T,
  options?: Omit<ApiRequestOptions, "method" | "jsonBody">) {
  return apiRequest(path, validate, options);
}

type Health = { status: "ok"; service: "stockpilot-api"; version: string };
type Readiness = { status: "ok"; database: "connected" };

export function checkHealth(signal: AbortSignal) {
  return apiGet("/api/v1/health", (data): data is Health =>
    typeof data === "object" && data !== null &&
    "status" in data && data.status === "ok" &&
    "service" in data && data.service === "stockpilot-api" &&
    "version" in data && typeof data.version === "string", { signal, timeoutMs: 60_000 });
}

export function checkReadiness(signal: AbortSignal) {
  return apiGet("/api/v1/ready", (data): data is Readiness =>
    typeof data === "object" && data !== null &&
    "status" in data && data.status === "ok" &&
    "database" in data && data.database === "connected", { signal, timeoutMs: 60_000 });
}
