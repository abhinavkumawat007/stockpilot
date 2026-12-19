"use server";

import type { AuthError, SupabaseClient } from "@supabase/supabase-js";
import { redirect } from "next/navigation";
import { getSafeRedirect, isValidEmail } from "@/lib/auth";
import { clearAuthFlow, getAuthSettings, getVerificationState, setAuthFlow, setVerificationPending } from "@/lib/auth-flow";
import { configurationError, getSupabaseConfig } from "@/lib/supabase/config";
import { isRecoveryConfigured } from "@/lib/recovery-grant";
import {
  callbackUrl,
  createServerSupabaseClient,
  getConfirmedUser,
  hasRecoverySession,
} from "@/lib/supabase/server";

export type AuthState = { error?: string; message?: string; retryAt?: number };

const unavailable = "Authentication is unavailable right now. Please try again.";
const invalidEmail = "Enter a valid email address.";
const invalidSite = "Authentication links are unavailable. Please try again later.";
const invalidReset = "This reset link is invalid or expired. Request a new link.";
const deliveryUnavailable = "Email verification is unavailable right now. Please try again later.";
const googleUnavailable = "Google sign-in is unavailable right now. Use email or try again later.";
const verificationMessage = "If verification is needed, check your inbox for a confirmation link. Open it in this browser.";
const genericAccountErrors = ["user_already_exists", "email_exists", "user_not_found", "email_not_confirmed"];

function field(form: FormData, name: string) {
  if (!(form instanceof FormData)) return "";
  const value = form.get(name);
  return typeof value === "string" ? value : "";
}

function readEmail(form: FormData) {
  const value = field(form, "email").trim();
  return isValidEmail(value) ? value : null;
}

function passwordError(form: FormData, password: string) {
  if (password.length < 8 || password.length > 128) {
    return "Use 8 to 128 characters for your password.";
  }
  if (password !== field(form, "confirmPassword")) return "Passwords do not match.";
}

function errorMessage(error: AuthError) {
  if (error.status === 429) return "Too many attempts. Wait a few minutes and try again.";
  switch (error.code) {
    case "invalid_credentials":
    case "user_not_found":
    case "email_not_confirmed":
      return "Incorrect email or password. If you recently registered, confirm your email first.";
    case "weak_password":
      return "Choose a stronger password with a mix of letters, numbers and symbols.";
    case "same_password":
      return "Choose a password different from your current one.";
    case "email_address_invalid":
      return invalidEmail;
    case "session_expired":
    case "session_not_found":
    case "reauthentication_needed":
      return invalidReset;
    default:
      return unavailable;
  }
}

async function finishSignIn(client: SupabaseClient, next = "/dashboard"): Promise<AuthState> {
  const verified = await client.auth.getClaims().catch(() => null);
  const user = await getConfirmedUser(client);
  if (!user || user.id !== verified?.data?.claims.sub) {
    await client.auth.signOut({ scope: "local" }).catch(() => null);
    return { error: "We couldn’t verify your session. Please sign in again." };
  }
  await clearAuthFlow();
  redirect(getSafeRedirect(next));
}

export async function login(_previous: AuthState, form: FormData): Promise<AuthState> {
  const email = readEmail(form);
  const password = field(form, "password");
  if (!email) return { error: invalidEmail };
  if (!password || password.length > 128) return { error: "Enter your password." };

  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  const result = await client.auth.signInWithPassword({ email, password }).catch(() => null);
  if (!result) return { error: unavailable };
  if (result.error) return { error: errorMessage(result.error) };
  return finishSignIn(client, field(form, "next"));
}

export async function register(_previous: AuthState, form: FormData): Promise<AuthState> {
  const email = readEmail(form);
  if (!email) return { error: invalidEmail };
  const password = field(form, "password");
  const validationError = passwordError(form, password);
  if (validationError) return { error: validationError };

  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  const emailRedirectTo = await callbackUrl();
  if (!emailRedirectTo) return { error: invalidSite };
  const settings = await getAuthSettings();
  if (!settings?.emailEnabled || !settings.confirmationsRequired || settings.signupDisabled) {
    return { error: deliveryUnavailable };
  }

  const result = await client.auth.signUp({ email, password, options: { emailRedirectTo } }).catch(() => null);
  if (!result) return { error: unavailable };
  if (result.data.session) {
    await client.auth.signOut({ scope: "local" }).catch(() => null);
    return { error: deliveryUnavailable };
  }
  if (result.error && !genericAccountErrors.includes(result.error.code ?? "")) {
    return { error: errorMessage(result.error) };
  }
  await setVerificationPending(email);
  redirect("/verify-email");
}

export async function resendVerification(_previous: AuthState, form: FormData): Promise<AuthState> {
  const email = readEmail(form);
  if (!email) return { error: invalidEmail };
  const { retryAt } = await getVerificationState();
  if (retryAt) return { error: "Wait before requesting another verification link.", retryAt };
  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  const emailRedirectTo = await callbackUrl();
  if (!emailRedirectTo) return { error: invalidSite };
  const settings = await getAuthSettings();
  if (!settings?.emailEnabled || !settings.confirmationsRequired) return { error: deliveryUnavailable };
  const result = await client.auth.resend({ type: "signup", email, options: { emailRedirectTo } }).catch(() => null);
  if (!result) return { error: unavailable };
  const nextRetry = await setVerificationPending(email);
  if (result.error && !genericAccountErrors.includes(result.error.code ?? "")) {
    return { error: errorMessage(result.error), retryAt: nextRetry };
  }
  return { message: verificationMessage, retryAt: nextRetry };
}

export async function googleSignIn(): Promise<AuthState> {
  const client = await createServerSupabaseClient("write");
  const config = getSupabaseConfig();
  const redirectTo = await callbackUrl();
  if (!client || !config || !redirectTo) return { error: googleUnavailable };
  const settings = await getAuthSettings();
  if (!settings?.googleEnabled) return { error: googleUnavailable };
  const result = await client.auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo, skipBrowserRedirect: true, queryParams: { prompt: "select_account" } },
  }).catch(() => null);
  if (!result?.data.url || result.error || !URL.canParse(result.data.url)) return { error: googleUnavailable };
  const destination = new URL(result.data.url);
  if (destination.origin !== config.url || destination.pathname !== "/auth/v1/authorize" ||
    destination.username || destination.password || destination.searchParams.get("provider") !== "google") {
    return { error: googleUnavailable };
  }
  await setAuthFlow("oauth");
  redirect(destination.href);
}

export async function forgotPassword(_previous: AuthState, form: FormData): Promise<AuthState> {
  const email = readEmail(form);
  if (!email) return { error: invalidEmail };
  if (!isRecoveryConfigured()) return { error: "Password recovery is unavailable right now. Please try again later." };

  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  const redirectTo = await callbackUrl();
  if (!redirectTo) return { error: invalidSite };

  const result = await client.auth.resetPasswordForEmail(email, { redirectTo }).catch(() => null);
  if (!result) return { error: unavailable };
  if (result.error && !genericAccountErrors.includes(result.error.code ?? "")) {
    return { error: errorMessage(result.error) };
  }
  await setAuthFlow("recovery");
  return { message: "If you have an account, check your email for a reset link. Open the newest link to choose a new password." };
}

export async function resetPassword(_previous: AuthState, form: FormData): Promise<AuthState> {
  const password = field(form, "password");
  const validationError = passwordError(form, password);
  if (validationError) return { error: validationError };

  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  if (!(await hasRecoverySession(client)) || !(await getConfirmedUser(client))) return { error: invalidReset };

  const result = await client.auth.updateUser({ password }).catch(() => null);
  if (!result) return { error: unavailable };
  if (result.error) return { error: errorMessage(result.error) };
  return finishSignIn(client);
}

export async function logout(): Promise<AuthState> {
  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  const result = await client.auth.signOut({ scope: "local" }).catch(() => null);
  if (!result || result.error) return { error: "Couldn’t sign out. Please try again." };
  await clearAuthFlow();
  redirect("/login");
}
