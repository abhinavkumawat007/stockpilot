import "server-only";

import { createServerClient } from "@supabase/ssr";
import type { SupabaseClient } from "@supabase/supabase-js";
import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { authCookieOptions, getSupabaseConfig } from "./config";
import { isLoopback, parseOrigin } from "@/lib/origin";
import { hasRecoveryGrant, recoveryWindowSeconds } from "@/lib/recovery-grant";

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

export async function getConfirmedUser(client: SupabaseClient) {
  // Use Auth's authoritative user record, never editable user_metadata.
  const result = await client.auth.getUser().catch(() => null);
  const user = result?.data.user;
  return user?.email && user.email_confirmed_at ? { id: user.id, email: user.email } : null;
}

export async function redirectIfSignedIn() {
  const client = await createServerSupabaseClient();
  if (client && await getConfirmedUser(client)) redirect("/dashboard");
}

export async function requireDashboardUser(): Promise<{ id: string; email: string }> {
  const client = await createServerSupabaseClient();
  if (!client) redirect("/login?error=config");

  const user = await getConfirmedUser(client);
  if (!user) redirect("/login?error=auth");
  return user;
}

export async function requireDashboardEmail(): Promise<string> {
  return (await requireDashboardUser()).email;
}

export async function hasRecoverySession(client: SupabaseClient): Promise<boolean> {
  // Token-hash recovery requires a server-signed grant tied to the JWT
  // session. Legacy PKCE recovery retains its verified AMR check.
  const result = await client.auth.getClaims().catch(() => null);
  const claims = result?.data?.claims;
  if (!claims?.sub) return false;
  if (await hasRecoveryGrant(claims)) return true;
  if (!Array.isArray(claims.amr)) return false;
  const now = Math.floor(Date.now() / 1000);
  return claims.amr.some(
    (entry) =>
      typeof entry === "object" &&
      entry?.method === "recovery" &&
      Number.isSafeInteger(entry.timestamp) &&
      entry.timestamp >= now - recoveryWindowSeconds &&
      entry.timestamp <= now + 30,
  );
}

export async function canResetPassword() {
  const client = await createServerSupabaseClient();
  return client !== null && Boolean(await getConfirmedUser(client)) && hasRecoverySession(client);
}
