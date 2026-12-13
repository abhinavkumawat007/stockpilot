import { isLoopback, parseOrigin } from "@/lib/origin";

export const configurationError =
  "Supabase authentication is not configured. Check the project URL and publishable key in frontend/.env.local, then restart Next.js.";

export function getSupabaseConfig() {
  const url = parseOrigin(process.env.NEXT_PUBLIC_SUPABASE_URL);
  const publishableKey = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

  if (!url || !publishableKey || !/^sb_publishable_[\w-]+$/.test(publishableKey)) {
    return null;
  }

  return { url: url.origin, publishableKey };
}

export function isSupabaseConfigured() {
  return getSupabaseConfig() !== null;
}

// The browser client needs access to refresh the session. Only allow
// insecure transport on the local development host.
export function authCookieOptions(host: string) {
  return { path: "/", sameSite: "lax" as const, secure: !isLoopback(host) };
}
