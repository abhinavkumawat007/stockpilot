"use client";

import { useActionState, useEffect, useRef, useState } from "react";
import { ChevronDown, LogOut } from "lucide-react";
import { logout } from "@/app/auth/actions";
import { Button } from "@/components/ui/button";

export function AccountStatus({ email }: { email: string }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function dismiss(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);

  return (
    <div
      className="account"
      ref={root}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          setOpen(false);
          trigger.current?.focus();
        }
      }}
    >
      <button
        type="button"
        className="account-toggle"
        ref={trigger}
        aria-label="Account menu"
        aria-expanded={open}
        aria-controls="profile-details"
        onClick={() => setOpen(!open)}
      >
        <span className="avatar">{email.slice(0, 1).toUpperCase()}</span>
        <ChevronDown size={15} />
      </button>
      <div className="profile-details panel" id="profile-details" hidden={!open}>
        <span>Signed in as</span>
        <p>{email}</p>
        <SignOutForm />
      </div>
    </div>
  );
}

export function SignOutForm() {
  const [state, signOut, pending] = useActionState(logout, {});
  return (
    <form action={signOut}>
      <Button variant="ghost" type="submit" loading={pending}>
        {!pending && <LogOut size={16} />} {pending ? "Signing out…" : "Sign out"}
      </Button>
      {state.error && <p role="alert">{state.error}</p>}
    </form>
  );
}
