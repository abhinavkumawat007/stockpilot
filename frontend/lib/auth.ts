import { configurationError } from "@/lib/supabase/config";

export function isValidEmail(value: string) {
  if (value.length > 254) return false;
  const [local, domain, ...extra] = value.split("@");
  return extra.length === 0 && Boolean(domain) && local.length <= 64 &&
    /^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+$/.test(local) &&
    !local.startsWith(".") && !local.endsWith(".") && !local.includes("..") &&
    domain.split(".").length > 1 &&
    domain.split(".").every((part) => /^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$/.test(part));
}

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
    case "expired":
      return "This link is invalid or expired. Request a new link and open it in the same browser.";
    case "recovery-expired":
      return "This reset link is invalid, expired or already used. Request a new link.";
    case "recovery-unavailable":
      return "Password recovery is unavailable right now. Please try again later.";
    case "oauth-cancelled":
      return "Google sign-in was canceled. You can try again.";
    case "oauth":
      return "Google sign-in could not be completed. Please try again or use email.";
    case "unverified":
      return "Confirm your email before accessing your workspace.";
    case "auth":
      return "We couldn’t verify your session. Please sign in again.";
    default:
      return "";
  }
}
