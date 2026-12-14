import { parseOrigin } from "@/lib/origin";

export type ApiRequestOptions = {
  timeoutMs?: number;
  signal?: AbortSignal;
  accessToken?: string;
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
};

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

const base = parseOrigin(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000");

export async function apiRequest<T>(
  path: `/api/v1/${string}`,
  validate: (data: unknown) => data is T,
  { timeoutMs = 8000, signal, accessToken, method = "GET", body }: ApiRequestOptions = {},
): Promise<T> {
  if (!base) throw new ApiError("Check NEXT_PUBLIC_API_URL.", 0);
  const timeout = AbortSignal.timeout(timeoutMs);
  try {
    const response = await fetch(base.origin + path, {
      method,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
      redirect: "error",
      signal: signal ? AbortSignal.any([timeout, signal]) : timeout,
      headers: {
        Accept: "application/json",
        ...(body !== undefined && { "Content-Type": "application/json" }),
        ...(accessToken && { Authorization: `Bearer ${accessToken}` }),
      },
    });
    if (!response.ok) {
      const error: unknown = await response.json().catch(() => null);
      const detail = error && typeof error === "object" && "detail" in error && typeof error.detail === "string"
        && catalogErrors.has(error.detail) ? error.detail : "API request failed.";
      throw new ApiError(detail, response.status);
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
  "A category with this name already exists.", "A product with this SKU already exists.",
  "Category is in use by a product.", "Base unit cannot change after inventory is recorded.",
  "Category not found.", "Product not found.",
]);

export function apiGet<T>(path: `/api/v1/${string}`, validate: (value: unknown) => value is T,
  options?: Omit<ApiRequestOptions, "method" | "body">) {
  return apiRequest(path, validate, options);
}

type Health = { status: "ok"; service: "stockpilot-api"; version: string };
type Readiness = { status: "ok"; database: "connected" };

export function checkHealth(signal: AbortSignal) {
  return apiGet("/api/v1/health", (data): data is Health =>
    typeof data === "object" && data !== null &&
    "status" in data && data.status === "ok" &&
    "service" in data && data.service === "stockpilot-api" &&
    "version" in data && typeof data.version === "string", { signal });
}

export function checkReadiness(signal: AbortSignal) {
  return apiGet("/api/v1/ready", (data): data is Readiness =>
    typeof data === "object" && data !== null &&
    "status" in data && data.status === "ok" &&
    "database" in data && data.database === "connected", { signal });
}
