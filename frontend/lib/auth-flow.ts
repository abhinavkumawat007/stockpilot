import "server-only";

import { cookies, headers } from "next/headers";
import { isValidEmail } from "@/lib/auth";
import { clearRecoveryGrant } from "@/lib/recovery-grant";
import { authCookieOptions, getSupabaseConfig } from "@/lib/supabase/config";

const pendingEmail = "stockpilot_pending_email";
const retryCookie = "stockpilot_email_retry";
const flowCookie = "stockpilot_auth_flow";

export const resendCooldown = 60;
export type AuthFlow = "signup" | "recovery" | "oauth";

async function cookieOptions(maxAge: number) {
  return {
    ...authCookieOptions((await headers()).get("host") ?? ""),
    httpOnly: true,
    maxAge,
  };
}

export async function setAuthFlow(flow: AuthFlow) {
  (await cookies()).set(flowCookie, flow, await cookieOptions(3600));
}

export async function getAuthFlow(): Promise<AuthFlow | undefined> {
  const flow = (await cookies()).get(flowCookie)?.value;
  if (flow === "signup" || flow === "recovery" || flow === "oauth") return flow;
}

export async function getVerificationState() {
  const store = await cookies();
  const email = store.get(pendingEmail)?.value ?? "";
  const now = Math.floor(Date.now() / 1000);
  const retry = Number(store.get(retryCookie)?.value);
  return {
    email: isValidEmail(email) ? email : "",
    now,
    retryAt: Number.isSafeInteger(retry) && retry > now && retry <= now + resendCooldown ? retry : 0,
  };
}

export async function setVerificationPending(email: string) {
  const store = await cookies();
  const retryAt = Math.floor(Date.now() / 1000) + resendCooldown;
  store.set(pendingEmail, email, await cookieOptions(3600));
  store.set(retryCookie, String(retryAt), await cookieOptions(resendCooldown));
  await setAuthFlow("signup");
  return retryAt;
}

export async function clearAuthFlow() {
  const store = await cookies();
  const options = await cookieOptions(0);
  for (const name of [pendingEmail, retryCookie, flowCookie]) store.set(name, "", options);
  await clearRecoveryGrant();
}

// These public provider settings are a safety gate for email registration.
// Supabase remains responsible for enforcing email ownership and rate limits.
export async function getAuthSettings() {
  const config = getSupabaseConfig();
  if (!config) return null;
  try {
    const response = await fetch(new URL("/auth/v1/settings", config.url), {
      headers: { apikey: config.publishableKey },
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) return null;
    const data: unknown = await response.json();
    if (!data || typeof data !== "object" || !("external" in data)) return null;
    const external = data.external;
    if (!external || typeof external !== "object") return null;
    return {
      emailEnabled: "email" in external && external.email === true,
      googleEnabled: "google" in external && external.google === true,
      confirmationsRequired: "mailer_autoconfirm" in data && data.mailer_autoconfirm === false,
      signupDisabled: "disable_signup" in data && data.disable_signup === true,
    };
  } catch {
    return null;
  }
}
