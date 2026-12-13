"use server";

import type { AuthError, SupabaseClient } from "@supabase/supabase-js";
import { redirect } from "next/navigation";
import { getSafeRedirect } from "@/lib/auth";
import { configurationError } from "@/lib/supabase/config";
import {
  callbackUrl,
  createServerSupabaseClient,
  hasRecoverySession,
} from "@/lib/supabase/server";

export type AuthState = { error?: string; message?: string };

const unavailable = "Authentication is unavailable right now. Please try again.";
const invalidEmail = "Enter a valid email address.";
const invalidSite = "Check the frontend SITE_URL before requesting an email link.";
const invalidReset = "This reset link is invalid or expired. Request a new link.";

function field(form: FormData, name: string) {
  if (!(form instanceof FormData)) return "";
  const value = form.get(name);
  return typeof value === "string" ? value : "";
}

function readEmail(form: FormData) {
  const value = field(form, "email").trim();
  return value.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)
    ? value
    : null;
}

function passwordError(form: FormData, password: string) {
  if (password.length < 8 || password.length > 128) {
    return "Use 8 to 128 characters for your password.";
  }
  if (password !== field(form, "confirmPassword")) {
    return "Passwords do not match.";
  }
}

function errorMessage(error: AuthError) {
  if (error.status === 429) return "Too many attempts. Wait a few minutes and try again.";

  switch (error.code) {
    case "invalid_credentials":
    case "user_not_found":
      return "Incorrect email or password.";
    case "email_not_confirmed":
      return "Confirm your email before signing in.";
    case "weak_password":
      return "Choose a stronger password with a mix of letters, numbers and symbols.";
    case "same_password":
      return "Choose a password different from your current one.";
    case "email_address_invalid":
      return invalidEmail;
    case "email_address_not_authorized":
      return "This Supabase project cannot send email to that address. Check its email settings.";
    case "signup_disabled":
    case "email_provider_disabled":
      return "Email registration is disabled in Supabase.";
    case "session_expired":
    case "session_not_found":
    case "reauthentication_needed":
      return invalidReset;
    default:
      return error.status === 401 ? configurationError : unavailable;
  }
}

async function finishSignIn(client: SupabaseClient, next = "/dashboard"): Promise<AuthState> {
  // Persist any immediate token rotation in this action's response before
  // Next renders the redirect target in an internal request.
  const verified = await client.auth.getClaims().catch(() => null);
  if (!verified?.data?.claims.sub) return { error: unavailable };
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

  const result = await client.auth.signUp({
    email,
    password,
    options: { emailRedirectTo },
  }).catch(() => null);
  if (!result) return { error: unavailable };
  if (result.data.session) return finishSignIn(client);
  if (result.error && !["user_already_exists", "email_exists"].includes(result.error.code ?? "")) {
    return { error: errorMessage(result.error) };
  }
  return {
    message: "Check your email for a confirmation link. Open it in this browser, or sign in if you already have an account.",
  };
}

export async function forgotPassword(_previous: AuthState, form: FormData): Promise<AuthState> {
  const email = readEmail(form);
  if (!email) return { error: invalidEmail };

  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  const redirectTo = await callbackUrl();
  if (!redirectTo) return { error: invalidSite };

  const result = await client.auth.resetPasswordForEmail(email, { redirectTo }).catch(() => null);
  if (!result) return { error: unavailable };
  if (result.error && result.error.code !== "user_not_found") {
    return { error: errorMessage(result.error) };
  }
  return {
    message: "If you have an account, check your email for a reset link. Open it in this browser.",
  };
}

export async function resetPassword(_previous: AuthState, form: FormData): Promise<AuthState> {
  const password = field(form, "password");
  const validationError = passwordError(form, password);
  if (validationError) return { error: validationError };

  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  if (!(await hasRecoverySession(client))) return { error: invalidReset };

  const result = await client.auth.updateUser({ password }).catch(() => null);
  if (!result) return { error: unavailable };
  if (result.error) return { error: errorMessage(result.error) };
  redirect("/dashboard");
}

export async function logout(): Promise<AuthState> {
  const client = await createServerSupabaseClient("write");
  if (!client) return { error: configurationError };
  const result = await client.auth.signOut({ scope: "local" }).catch(() => null);
  if (!result || result.error) return { error: "Couldn’t sign out. Please try again." };
  redirect("/login");
}
