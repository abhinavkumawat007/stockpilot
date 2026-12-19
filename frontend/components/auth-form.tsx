"use client";

import { useActionState, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Eye, EyeOff, MailCheck } from "lucide-react";
import { forgotPassword, googleSignIn, login, register, resendVerification, resetPassword, type AuthState } from "@/app/auth/actions";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/feedback";
import { Button, IconButton } from "@/components/ui/button";

const forms = {
  signin: { action: login, label: "Sign in" },
  signup: { action: register, label: "Create account" },
  forgot: { action: forgotPassword, label: "Send reset link" },
  reset: { action: resetPassword, label: "Update password" },
  resend: { action: resendVerification, label: "Resend verification email" },
};

type AuthFormProps = {
  mode: keyof typeof forms;
  next?: string;
  initialError?: string;
  initialEmail?: string;
  initialRetryAt?: number;
  initialTime?: number;
};

function PasswordField({ confirm = false, current = false, disabled = false }) {
  const [visible, setVisible] = useState(false);
  const name = confirm ? "confirmPassword" : "password";
  const label = confirm ? "Confirm password" : "Password";
  return (
    <Input
      label={label}
      labelAction={current && <Link href="/forgot-password">Forgot password?</Link>}
      id={name}
      name={name}
      type={visible ? "text" : "password"}
      autoComplete={current ? "current-password" : "new-password"}
      placeholder={current || confirm ? undefined : "8–128 characters"}
      minLength={current ? 1 : 8}
      maxLength={128}
      required
      disabled={disabled}
      endAction={
        <IconButton
          label={`${visible ? "Hide" : "Show"} ${confirm ? "confirmation " : ""}password`}
          aria-pressed={visible}
          disabled={disabled}
          onClick={() => setVisible(!visible)}
        >
          {visible ? <EyeOff size={17} /> : <Eye size={17} />}
        </IconButton>
      }
    />
  );
}

function GoogleMark() {
  return (
    <svg width="19" height="19" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
      <path fill="#4285F4" d="M43.61 24.46c0-1.36-.12-2.66-.35-3.92H24v7.42h11.01a9.4 9.4 0 0 1-4.08 6.17v5h6.61c3.86-3.56 6.07-8.8 6.07-14.67Z"/>
      <path fill="#34A853" d="M24 44c5.51 0 10.13-1.83 13.54-4.87l-6.61-5c-1.83 1.23-4.17 1.96-6.93 1.96-5.32 0-9.84-3.59-11.45-8.42H5.74v5.16A20 20 0 0 0 24 44Z"/>
      <path fill="#FBBC05" d="M12.55 27.67a12.02 12.02 0 0 1 0-7.34v-5.16H5.74a20 20 0 0 0 0 17.66l6.81-5.16Z"/>
      <path fill="#EA4335" d="M24 11.91c3 0 5.69 1.03 7.81 3.06l5.86-5.86A19.18 19.18 0 0 0 24 4 20 20 0 0 0 5.74 15.17l6.81 5.16c1.61-4.83 6.13-8.42 11.45-8.42Z"/>
    </svg>
  );
}

export function AuthForm({ mode, next, initialError, initialEmail = "", initialRetryAt = 0, initialTime = 0 }: AuthFormProps) {
  const { action, label } = forms[mode];
  const [state, submit, pending] = useActionState<AuthState, FormData>(action, { error: initialError });
  const [googleState, googleSubmit, googlePending] = useActionState<AuthState>(googleSignIn, {});
  const [email, setEmail] = useState(initialEmail);
  const [now, setNow] = useState(initialTime);
  const retryAt = state.retryAt ?? initialRetryAt;
  const remaining = Math.max(0, retryAt - now);
  useEffect(() => {
    if (!retryAt) return;
    const timer = window.setInterval(() => {
      const current = Math.floor(Date.now() / 1000);
      setNow(current);
      if (current >= retryAt) window.clearInterval(timer);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [retryAt]);

  if (state.message && mode !== "resend") {
    return <Alert tone="success" icon={<MailCheck size={20} />}>{state.message}</Alert>;
  }

  const oauth = mode === "signin" || mode === "signup";
  const busy = pending || googlePending;
  return (
    <div className="auth-actions">
      {oauth && (
        <>
          <form action={googleSubmit} aria-busy={googlePending}>
            <Button type="submit" variant="outline" className="auth-google" loading={googlePending} disabled={busy}>
              {!googlePending && <GoogleMark />} {googlePending ? "Connecting…" : "Continue with Google"}
            </Button>
            {googleState.error && <Alert tone="danger">{googleState.error}</Alert>}
          </form>
          <div className="auth-divider"><span>or continue with email</span></div>
        </>
      )}
      <form className="auth-form" action={submit} aria-busy={pending}>
        {next && <input type="hidden" name="next" value={next} />}
        {mode !== "reset" && (
          <Input
            label="Email" id="email" name="email" type="email" autoComplete="email"
            placeholder="you@company.com" maxLength={254} required disabled={busy}
            value={email} onChange={(event) => setEmail(event.target.value)}
          />
        )}
        {mode !== "forgot" && mode !== "resend" && <PasswordField current={mode === "signin"} disabled={busy} />}
        {(mode === "signup" || mode === "reset") && <PasswordField confirm disabled={busy} />}
        {state.error && <Alert tone="danger">{state.error}</Alert>}
        {state.message && <Alert tone="success">{state.message}</Alert>}
        <Button type="submit" loading={pending} disabled={busy || (mode === "resend" && remaining > 0)}>
          {pending ? "Please wait…" : mode === "resend" && remaining > 0
            ? `Resend in ${remaining}s` : <>{label} <ArrowRight size={17} aria-hidden /></>}
        </Button>
        {mode === "signin" && <Link className="auth-resend-link" href="/verify-email">Need to verify your email?</Link>}
      </form>
    </div>
  );
}
