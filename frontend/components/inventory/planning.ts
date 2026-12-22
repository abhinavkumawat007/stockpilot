import { isExposure, type SimulationRequest } from "@/lib/exposure";
import { isPlanning, isPolicyResult, isRecommendation, isSchedule, type PolicyWrite } from "@/lib/replenishment";
import { request } from "./client";

function path(resource: "policies" | "inbound" | "readiness" | "recommendations" | "exposure" | "simulations", product: string) {
  return "replenishment/" + resource + "?" + new URLSearchParams({ product_id: product });
}

export const planning = {
  exposure: (product: string, signal?: AbortSignal) => request(path("exposure", product), isExposure, { signal }),
  simulate: (product: string, payload: SimulationRequest, signal?: AbortSignal) =>
    request(path("simulations", product), isExposure, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), signal,
    }),
  recommendation: (product: string, signal?: AbortSignal) =>
    request(path("recommendations", product), isRecommendation, { signal }),
  readiness: (product: string, signal?: AbortSignal) => request(path("readiness", product), isPlanning, { signal }),
  inbound: (product: string, signal?: AbortSignal) => request(path("inbound", product), isSchedule, { signal }),
  policy: (product: string, signal?: AbortSignal) => request(path("policies", product), isPolicyResult, { signal }),
  approve: (product: string, policy: PolicyWrite) => request(path("policies", product), isPolicyResult, {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(policy),
  }),
};
