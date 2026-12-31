import { isExposure } from "@/lib/exposure";
import { isPlanning, isPolicyResult, isRecommendation, isSchedule } from "@/lib/replenishment";
import type { NextRequest } from "next/server";
import { ApiError, apiRequest } from "@/lib/api";
import { isLoopback, parseOrigin } from "@/lib/origin";
import { isCategory, isEmpty, isId, isMovementHistoryItem, isPage, isPostedMovement, isProduct, isProductDeletion, isWorkspace } from "@/lib/inventory";
import { isAssociation, isOrder, isOrderSummary, isReceipt, isSupplier } from "@/lib/purchasing";
import { isForecastSnapshot, isBusinessDate, isChallengerUnavailable, isForecast, isImportPreview, isImportResult, isReadiness, isSale } from "@/lib/sales";
import { isDashboardOverview } from "@/lib/dashboard-overview";
import { createServerSupabaseClient, getConfirmedUser } from "@/lib/supabase/server";

const cacheHeaders = { "Cache-Control": "private, no-store" };
const requestLimit = 32_768;
type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
type Path = { params: Promise<{ path: string[] }> };

function operation(path: string[], method: Method): ((value: unknown) => boolean) | null {
  const [resource, id, action, productId] = path;
  if (resource === "replenishment" && path.length === 2) {
    if (id === "policies" && (method === "GET" || method === "PUT")) return isPolicyResult;
    if (id === "readiness" && method === "GET") return isPlanning;
    if (id === "recommendations" && method === "GET") return isRecommendation;
    if ((id === "exposure" && method === "GET") || (id === "simulations" && method === "POST")) return isExposure;
    if (id === "inbound" && method === "GET") return isSchedule;
    return null;
  }
  if (resource === "sales") {
    if (path.length === 1) return method === "GET" ? isPage(isSale) : method === "POST" ? isSale : null;
    if (path.length === 3 && id === "imports") {
      if (method === "POST") return action === "preview" ? isImportPreview : action === "commit" ? isImportResult : null;
      if (method === "GET" && isId(action)) return isImportResult;
    }
    if (path.length === 4 && isId(id) && isBusinessDate(action)) {
      if (productId === "revisions" && method === "GET") return isPage(isSale);
      if (productId === "corrections" && method === "POST") return isSale;
    }
    return null;
  }
  if (resource === "forecasts") {
    if (path.length === 1 && method === "GET") return isForecast;
    return path.length === 2 && id === "readiness" && method === "GET" ? isReadiness : null;
  }
  if (resource === "dashboard") {
    return path.length === 2 && id === "overview" && method === "GET" ? isDashboardOverview : null;
  }
  if (resource === "suppliers") {
    if (path.length === 1) return method === "GET" ? isPage(isSupplier) : method === "POST" ? isSupplier : null;
    if (!isId(id)) return null;
    if (path.length === 2 && (method === "GET" || method === "PATCH")) return isSupplier;
    if (path.length === 3) {
      if (action === "products" && method === "GET") return isPage(isAssociation);
      if ((action === "archive" || action === "restore") && method === "POST") return isSupplier;
    }
    if (path.length === 4 && action === "products" && isId(productId)) {
      return method === "PATCH" ? isAssociation : method === "DELETE" ? isEmpty : null;
    }
    return null;
  }
  if (resource === "purchase-orders") {
    if (path.length === 1) return method === "GET" ? isPage(isOrderSummary) : method === "POST" ? isOrder : null;
    if (!isId(id)) return null;
    if (path.length === 2 && (method === "GET" || method === "PATCH")) return isOrder;
    if (path.length === 3) {
      if (action === "receipts") return method === "GET" ? isPage(isReceipt) : method === "POST" ? isReceipt : null;
      if ((action === "submit" || action === "cancel") && method === "POST") return isOrder;
    }
    return null;
  }
  if (path.length === 1) {
    if (resource === "workspace") return method === "GET" ? isWorkspace : null;
    if (resource === "products") return method === "GET" ? isPage(isProduct) : method === "POST" ? isProduct : null;
    if (resource === "categories") return method === "GET" ? isPage(isCategory) : method === "POST" ? isCategory : null;
    if (resource === "movements" && method === "GET") return isPage(isMovementHistoryItem);
  } else if (isId(id) && path.length === 2) {
    if (resource === "products" && method === "DELETE") return isProductDeletion;
    if (resource === "products" && (method === "GET" || method === "PATCH")) return isProduct;
    if (resource === "categories") return method === "DELETE" ? isEmpty : method === "GET" || method === "PATCH" ? isCategory : null;
    if (resource === "movements" && method === "GET") return isMovementHistoryItem;
  } else if (path.length === 3 && resource === "products" && isId(id)) {
    if (action === "movements") return method === "GET" ? isPage(isMovementHistoryItem) : method === "POST" ? isPostedMovement : null;
    if (method === "POST" && action === "opening-stock") return isPostedMovement;
    if (method === "POST" && (action === "archive" || action === "restore")) return isProduct;
  }
  return null;
}

const reply = (
  detail: string,
  status: number,
  extra?: { code?: string; can_archive?: boolean },
) => Response.json(
  { detail, ...(extra?.code ? { code: extra.code } : {}), ...(extra?.can_archive !== undefined ? { can_archive: extra.can_archive } : {}) },
  { status, headers: cacheHeaders },
);

async function readPayload(request: NextRequest, limit: number) {
  if (Number(request.headers.get("content-length")) > limit) return null;
  const reader = request.body?.getReader();
  if (!reader) return "";
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let payload = "";
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return payload + decoder.decode();
      size += value.byteLength;
      if (size > limit) {
        await reader.cancel();
        return null;
      }
      payload += decoder.decode(value, { stream: true });
    }
  } finally {
    reader.releaseLock();
  }
}

async function handle(request: NextRequest, context: Path, method: Method) {
  const { path } = await context.params;
  const guard = operation(path, method);
  const validate = guard === isForecast && request.nextUrl.searchParams.get("strategy") === "lightgbm"
    ? isChallengerUnavailable
    : guard === isForecast && request.nextUrl.searchParams.get("include_history") === "true" ? isForecastSnapshot : guard;
  if (!validate) return reply("Catalog operation not found.", 404);
  if (method !== "GET") {
    const configuredOrigin = process.env.SITE_URL;
    const trustedOrigin = configuredOrigin ? parseOrigin(configuredOrigin)?.origin
      : isLoopback(request.nextUrl.host) ? request.nextUrl.origin : undefined;
    if (!trustedOrigin || request.headers.get("origin") !== trustedOrigin) return reply("Request origin is not allowed.", 403);
  }

  const supabase = await createServerSupabaseClient("write");
  if (!supabase) return reply("Sign-in is not configured.", 503);
  const claims = await supabase.auth.getClaims().catch(() => null);
  if (!claims?.data?.claims.sub) return reply("Sign in to use inventory.", 401);
  const identity = await getConfirmedUser(supabase);
  if (!identity || identity.id !== claims.data.claims.sub) return reply("Sign in to use inventory.", 401);
  // getClaims verifies the cookie session. The bearer value stays inside this handler.
  const session = await supabase.auth.getSession().catch(() => null);
  if (!session?.data.session?.access_token) return reply("Sign in to use inventory.", 401);

  const creates = method === "POST" && (path.length === 1 || path[2] === "movements" || path[2] === "opening-stock" || path[2] === "receipts"
    || (path[0] === "sales" && (path[2] === "commit" || path[3] === "corrections")));
  const csv = path[0] === "sales" && path[1] === "imports" && method === "POST";
  const simulation = path[0] === "replenishment" && path[1] === "simulations" && method === "POST";
  const deleteProduct = method === "DELETE" && path[0] === "products";
  const archiveProduct = method === "POST" && path.length === 3 && path[0] === "products" && path[2] === "archive";
  const archiveHasBody = archiveProduct && (
    Number(request.headers.get("content-length") ?? "0") > 0
    || Boolean(request.headers.get("content-type"))
  );
  const hasBody = deleteProduct || archiveHasBody || simulation || method === "PUT" || method === "PATCH" || creates || csv;
  let jsonBody: string | undefined;
  if (hasBody) {
    try {
      if (!/^application\/json(?:;|$)/i.test(request.headers.get("content-type") ?? "")) return reply("Send JSON.", 415);
      const payload = await readPayload(request, csv ? 1_048_576 : simulation ? 8192 : requestLimit);
      if (payload === null) return reply("Request is too large.", 413);
      const body: unknown = JSON.parse(payload);
      if (!body || typeof body !== "object" || Array.isArray(body)) return reply("Invalid request.", 422);
      // Preserve numeric literals for Pydantic's strict whole-quantity validation.
      jsonBody = payload;
    } catch {
      return reply("Invalid request.", 422);
    }
  }

  const dashboardOverview = method === "GET" && path.length === 2 && path[0] === "dashboard" && path[1] === "overview";
  try {
    const data = await apiRequest(
      `/api/v1/${path.join("/")}${method === "GET" || method === "PUT" || simulation ? request.nextUrl.search : ""}`,
      (value): value is unknown => validate(value),
      {
        method,
        jsonBody,
        signal: request.signal,
        accessToken: session.data.session.access_token,
        ...(dashboardOverview && { timeoutMs: 60_000 }),
      },
    );
    if (method === "DELETE" && !deleteProduct) return new Response(null, { status: 204, headers: cacheHeaders });
    return Response.json(data, { status: creates ? 201 : 200, headers: cacheHeaders });
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401) return reply("Your session could not be verified. Sign in again.", 401);
      if (error.status === 404 && error.message === "API request failed.") {
        return reply("The running API does not serve this inventory endpoint.", 503);
      }
      if (error.status === 404 || error.status === 409) {
        return reply(error.message, error.status, { code: error.code, can_archive: error.canArchive });
      }
      if (error.status === 413 || error.status === 415) return reply(error.message, error.status);
      if (error.status === 422) return reply((path[0] === "sales" || path[0] === "forecasts" || simulation) && error.message !== "API request failed."
        || error.message === "Occurrence time cannot be in the future."
        ? error.message : "Check the submitted fields and try again.", 422);
      if (error.status === 503 && error.message === "Identity verification is unavailable.") return reply(error.message, 503);
    }
    return reply("The catalog service is unavailable. Try again.", 503);
  }
}

export const GET = (request: NextRequest, context: Path) => handle(request, context, "GET");
export const POST = (request: NextRequest, context: Path) => handle(request, context, "POST");
export const PATCH = (request: NextRequest, context: Path) => handle(request, context, "PATCH");
export const DELETE = (request: NextRequest, context: Path) => handle(request, context, "DELETE");
export const PUT = (request: NextRequest, context: Path) => handle(request, context, "PUT");
