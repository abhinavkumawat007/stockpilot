"use client";

import { useActionState, useState } from "react";
import Link from "next/link";
import { ArrowRight, Eye, EyeOff, MailCheck } from "lucide-react";
import { forgotPassword, login, register, resetPassword } from "@/app/auth/actions";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/feedback";
import { Button, IconButton } from "@/components/ui/button";

const forms = {
  signin: { action: login, label: "Sign in" },
  signup: { action: register, label: "Create account" },
  forgot: { action: forgotPassword, label: "Send reset link" },
  reset: { action: resetPassword, label: "Update password" },
};

type AuthFormProps = {
  mode: keyof typeof forms;
  next?: string;
  initialError?: string;
};

function PasswordField({ confirm = false, current = false }) {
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
      endAction={
        <IconButton
          label={`${visible ? "Hide" : "Show"} ${confirm ? "confirmation " : ""}password`}
          aria-pressed={visible}
          onClick={() => setVisible(!visible)}
        >
          {visible ? <EyeOff size={17} /> : <Eye size={17} />}
        </IconButton>
      }
    />
  );
}

export function AuthForm({ mode, next, initialError }: AuthFormProps) {
  const { action, label } = forms[mode];
  const [state, submit, pending] = useActionState(action, { error: initialError });
  const [email, setEmail] = useState("");

  if (state.message) {
    return <Alert tone="success" icon={<MailCheck size={20} />}>{state.message}</Alert>;
  }

  return (
    <form className="auth-form" action={submit} aria-busy={pending}>
      {next && <input type="hidden" name="next" value={next} />}
      {mode !== "reset" && (
        <Input
          label="Email" id="email" name="email" type="email" autoComplete="email"
          placeholder="you@company.com" maxLength={254} required
          value={email} onChange={(event) => setEmail(event.target.value)}
        />
      )}
      {mode !== "forgot" && <PasswordField current={mode === "signin"} />}
      {(mode === "signup" || mode === "reset") && <PasswordField confirm />}
      {state.error && <Alert tone="danger">{state.error}</Alert>}
      <Button type="submit" loading={pending}>
        {pending ? "Please wait…" : <>{label} <ArrowRight size={17} aria-hidden /></>}
      </Button>
    </form>
  );
}
