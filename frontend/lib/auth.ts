import { configurationError } from "@/lib/supabase/config";

// Keep redirects on the implemented dashboard route. Never use an
// untrusted absolute URL, encoded path, or normalized path as a target.
export function getSafeRedirect(value?: string | null) {
  return value && /^\/dashboard(?:#[a-zA-Z][\w-]*)?$/.test(value)
    ? value
    : "/dashboard";
}

export function getAuthErrorMessage(code?: string) {
  switch (code) {
    case "config":
      return configurationError;
    case "callback":
      return "This email link is invalid or expired. Request a new link and open it in the same browser.";
    case "auth":
      return "We couldn’t verify your session. Please sign in again.";
    default:
      return "";
  }
}
