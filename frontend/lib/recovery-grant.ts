import "server-only";

import { createHmac, timingSafeEqual } from "node:crypto";
import type { JwtPayload } from "@supabase/supabase-js";
import { cookies, headers } from "next/headers";
import { authCookieOptions, getSupabaseConfig } from "@/lib/supabase/config";

const cookieName = "stockpilot_recovery_grant";
export const recoveryWindowSeconds = 15 * 60;

function recoveryKey() {
  const secret = process.env.STOCKPILOT_RECOVERY_SECRET;
  return secret && /^[a-f0-9]{64}$/i.test(secret) ? Buffer.from(secret, "hex") : null;
}

export function isRecoveryConfigured() {
  return recoveryKey() !== null;
}

function signature(claims: JwtPayload, expiresAt: number) {
  const key = recoveryKey();
  const config = getSupabaseConfig();
  // Supabase's session ID survives token refresh and changes on a new login.
  if (!key || !config || typeof claims.sub !== "string" || !claims.sub ||
    typeof claims.session_id !== "string" || !claims.session_id) return null;
  return createHmac("sha256", key)
    .update(JSON.stringify(["stockpilot-password-recovery-v1", config.url, claims.sub, claims.session_id, expiresAt]))
    .digest();
}

async function options(maxAge: number) {
  return { ...authCookieOptions((await headers()).get("host") ?? ""), httpOnly: true, maxAge };
}

// Call only after a successful recovery-token exchange and verification of its
// returned JWT. Supabase currently records verifyOtp as "otp" in signed AMR.
export async function setRecoveryGrant(claims: JwtPayload) {
  const expiresAt = Math.floor(Date.now() / 1000) + recoveryWindowSeconds;
  const mac = signature(claims, expiresAt);
  if (!mac) return false;
  (await cookies()).set(cookieName, expiresAt + "." + mac.toString("base64url"), await options(recoveryWindowSeconds));
  return true;
}

export async function hasRecoveryGrant(claims: JwtPayload) {
  const value = (await cookies()).get(cookieName)?.value ?? "";
  const match = /^(\d{1,12})\.([A-Za-z0-9_-]{43})$/.exec(value);
  if (!match) return false;
  const expiresAt = Number(match[1]);
  const now = Math.floor(Date.now() / 1000);
  if (expiresAt <= now || expiresAt > now + recoveryWindowSeconds) return false;
  const expected = signature(claims, expiresAt);
  const received = Buffer.from(match[2], "base64url");
  return expected !== null && expected.length === received.length && timingSafeEqual(expected, received);
}

export async function clearRecoveryGrant() {
  (await cookies()).set(cookieName, "", await options(0));
}
