import { catalog, request } from "@/components/inventory/client";
import { isPage } from "@/lib/inventory";
import { isForecastSnapshot, isChallengerUnavailable, isForecast, isImportPreview, isImportResult, isReadiness, isSale, type CsvUpload, type SalesValues } from "@/lib/sales";

const json = (payload: object): RequestInit => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
const salePage = isPage(isSale);
export const sales = {
  list: (query: string, signal: AbortSignal) => request("sales?" + query, salePage, { signal }),
  record: (payload: SalesValues & { product_id: string; business_date: string; idempotency_key: string }) => request("sales", isSale, json(payload)),
  correct: (product: string, date: string, payload: SalesValues & { expected_revision: number; correction_reason: string; idempotency_key: string }) =>
    request(`sales/${product}/${date}/corrections`, isSale, json(payload)),
  revisions: (path: string, signal: AbortSignal) => request("sales/" + path, salePage, { signal }),
  preview: (payload: CsvUpload) => request("sales/imports/preview", isImportPreview, json(payload)),
  commit: (payload: CsvUpload & { preview_digest: string; idempotency_key: string; confirmed: true }) => request("sales/imports/commit", isImportResult, json(payload)),
  importDetail: (id: string, signal: AbortSignal) => request("sales/imports/" + id, isImportResult, { signal }),
  forecast: (productId: string, origin?: string, signal?: AbortSignal) => {
    const query = new URLSearchParams({ product_id: productId });
    if (origin !== undefined) query.set("forecast_origin", origin);
    return request("forecasts?" + query, isForecast, { signal });
  },
  snapshot: (productId: string, origin: string, signal: AbortSignal) => {
    const query = new URLSearchParams({ product_id: productId, forecast_origin: origin, include_history: "true" });
    return request("forecasts?" + query, isForecastSnapshot, { signal });
  },
  challenger: (productId: string, origin?: string, signal?: AbortSignal) => {
    const query = new URLSearchParams({ product_id: productId, strategy: "lightgbm" });
    if (origin !== undefined) query.set("forecast_origin", origin);
    return request("forecasts?" + query, isChallengerUnavailable, { signal });
  },
  readiness: (query: string, signal: AbortSignal) => request("forecasts/readiness?" + query, isReadiness, { signal }),
};
export const productsForSales = (query: string, signal: AbortSignal) => catalog.products(query, signal);
