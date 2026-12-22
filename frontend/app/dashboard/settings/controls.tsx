"use client";

import { useActionState, useState } from "react";
import type { AuthState } from "@/app/auth/actions";
import { getWorkspace } from "@/components/inventory/client";
import { useRead } from "@/components/inventory/queries";
import { Button } from "@/components/ui/button";

export function ResetLink({ action }: { action: () => Promise<AuthState> }) {
  const [state, send, pending] = useActionState<AuthState>(action, {});
  return <form action={send}>
    <Button variant="secondary" loading={pending} type="submit">Send reset link</Button>
    {state.message && <p role="status">{state.message}</p>}
    {state.error && <p role="alert">{state.error}</p>}
  </form>;
}

export function WorkspaceInfo() {
  const [attempt, retry] = useState(0);
  const result = useRead("", attempt, getWorkspace);
  if (!result) return <p role="status">Loading workspace…</p>;
  if (!result.data) return <><p role="alert">{result.error}</p>
    <Button variant="outline" onClick={() => retry(n => n + 1)}>Retry</Button></>;
  return <p>Workspace ID · <code>{result.data.id}</code></p>;
}
