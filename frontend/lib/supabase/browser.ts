"use client";

import { createBrowserClient } from "@supabase/ssr";
import { authCookieOptions, getSupabaseConfig } from "@/lib/supabase/config";

export function getSupabase() {
  const config = getSupabaseConfig();
  if (!config || typeof window === "undefined") return null;

  // createBrowserClient reuses the browser instance. Only the server
  // callback is responsible for exchanging codes.
  return createBrowserClient(config.url, config.publishableKey, {
    cookieOptions: authCookieOptions(window.location.host),
    auth: { detectSessionInUrl: false },
  });
}
