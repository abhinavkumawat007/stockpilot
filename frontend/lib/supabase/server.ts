import "server-only";

import { createServerClient } from "@supabase/ssr";
import type { SupabaseClient } from "@supabase/supabase-js";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { authCookieOptions, getSupabaseConfig } from "./config";
import { isLoopback, parseOrigin } from "@/lib/origin";

export async function callbackUrl() {
  // Never build emailed links from arbitrary Host or forwarded headers.
  const configured = process.env.SITE_URL;
  const url = parseOrigin(configured || (await headers()).get("origin"));
  if (!url || (!configured && !isLoopback(url.host))) return null;
  return new URL("/auth/callback", url.origin).href;
}

export async function createServerSupabaseClient(mode: "read" | "write" = "read") {
  const config = getSupabaseConfig();
  if (!config) return null;

  const store = await cookies();
  const host = (await headers()).get("host") ?? "";
  return createServerClient(config.url, config.publishableKey, {
    cookieOptions: authCookieOptions(host),
    cookies: {
      getAll: () => store.getAll(),
      setAll(changes) {
        // Server Components read the request already refreshed by proxy.ts.
        // Actions and the callback must persist all issued/removed chunks.
        if (mode === "read") return;
        for (const { name, value, options } of changes) {
          store.set(name, value, options);
        }
      },
    },
  });
}

export async function requireDashboardUser(): Promise<{ id: string; email: string }> {
  const client = await createServerSupabaseClient();
  if (!client) redirect("/login?error=config");

  const result = await client.auth.getUser().catch(() => null);
  if (!result?.data.user?.email) redirect("/login?error=auth");
  return { id: result.data.user.id, email: result.data.user.email };
}

export async function requireDashboardEmail(): Promise<string> {
  return (await requireDashboardUser()).email;
}

export async function hasRecoverySession(client: SupabaseClient): Promise<boolean> {
  // Supabase records the authentication method and time in the signed JWT.
  // Do not infer password recovery from a URL parameter or browser cookie.
  const result = await client.auth.getClaims().catch(() => null);
  const claims = result?.data?.claims;
  if (!claims?.sub || !Array.isArray(claims.amr)) return false;
  const now = Math.floor(Date.now() / 1000);
  return claims.amr.some(
    (entry) =>
      typeof entry === "object" &&
      entry?.method === "recovery" &&
      Number.isSafeInteger(entry.timestamp) &&
      entry.timestamp >= now - 15 * 60 &&
      entry.timestamp <= now + 30,
  );
}

export async function canResetPassword() {
  const client = await createServerSupabaseClient();
  return client !== null && hasRecoverySession(client);
}
