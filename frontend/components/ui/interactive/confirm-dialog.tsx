"use client";

import { useRef, useState, type ReactElement, type ReactNode } from "react";
import { Button } from "../button";
import { Alert } from "../feedback";
import { Dialog, DialogClose, DialogContent, DialogTrigger } from "../dialog";
import "./interactive.css";

export function ConfirmDialog({
  trigger, title, description, confirmLabel = "Confirm", cancelLabel = "Cancel", confirmDisabled, children,
  destructive, onConfirm, onCancel, open: controlledOpen, onOpenChange, onCloseAutoFocus, errorMessage = "The action could not be completed. Try again.",
}: {
  trigger?: ReactElement;
  children?: (pending: boolean) => ReactNode;
  confirmDisabled?: boolean;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  onCloseAutoFocus?: (event: Event) => void;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  onConfirm: () => void | Promise<void>;
  onCancel?: () => void;
  errorMessage?: string;
}) {
  const [localOpen, setLocalOpen] = useState(false);
  const setOpen = onOpenChange ?? setLocalOpen;
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const running = useRef(false);
  const cancel = useRef<HTMLButtonElement>(null);

  function changeOpen(next: boolean) {
    if (running.current) return;
    setOpen(next);
    setFailed(false);
    if (!next) onCancel?.();
  }

  async function confirm() {
    if (running.current || confirmDisabled) return;
    running.current = true;
    setPending(true);
    setFailed(false);
    try {
      await onConfirm();
      setOpen(false);
    } catch {
      setFailed(true);
    } finally {
      running.current = false;
      setPending(false);
    }
  }

  return (
    <Dialog open={controlledOpen ?? localOpen} onOpenChange={changeOpen}>
      {trigger && <DialogTrigger asChild>{trigger}</DialogTrigger>}
      <DialogContent title={title} description={description} closeDisabled={pending} onCloseAutoFocus={onCloseAutoFocus}
        onOpenAutoFocus={(event) => { event.preventDefault(); cancel.current?.focus(); }}
        onEscapeKeyDown={(event) => { if (running.current) event.preventDefault(); }}
        onPointerDownOutside={(event) => { if (running.current) event.preventDefault(); }}>
        {children?.(pending)}
        {failed && <div className="confirm-error"><Alert tone="danger">{errorMessage}</Alert></div>}
        <div className="interactive-row confirm-actions">
          <DialogClose asChild><Button ref={cancel} variant="secondary" disabled={pending}>{cancelLabel}</Button></DialogClose>
          <Button variant={destructive ? "destructive" : "primary"} disabled={confirmDisabled} loading={pending} onClick={confirm}>{confirmLabel}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
