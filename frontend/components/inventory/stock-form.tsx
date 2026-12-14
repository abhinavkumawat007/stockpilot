"use client";

import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Alert } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { isId, type PostedMovement, type MovementType, type Product } from "@/lib/inventory";
import { catalog, errorText, InventoryApiError } from "./client";

export const stockActions = {
  opened: "Initialize stock", received: "Receive stock", shipped: "Ship stock", adjusted: "Adjust stock",
};
const confirmations = {
  opened: "Confirm opening stock", received: "Confirm receipt", shipped: "Confirm shipment", adjusted: "Confirm adjustment",
};
const number = new Intl.NumberFormat("en-US");
const max = BigInt(Number.MAX_SAFE_INTEGER);
const zero = BigInt(0);
type Attempt = { content: string; storageKey: string; id: string };

async function postingAttempt(content: string, workspaceId: string, productId: string): Promise<Attempt> {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(content));
  const hex = Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join("");
  const storageKey = `stockpilot:movement:${workspaceId}:${productId}:${hex}`;
  let id: string = crypto.randomUUID();
  try {
    const saved = sessionStorage.getItem(storageKey);
    if (saved && isId(saved)) id = saved;
    else sessionStorage.setItem(storageKey, id);
  } catch {
    // The dialog still retains the key when browser storage is unavailable.
  }
  return { content, storageKey, id };
}

function clearAttempt(attempt: Attempt) {
  try { sessionStorage.removeItem(attempt.storageKey); } catch { /* Browser storage is optional. */ }
}

function stockQuantity(raw: string, kind: MovementType) {
  if (!(kind === "adjusted" ? /^-?\d{1,16}$/ : /^\d{1,16}$/).test(raw)) return null;
  const input = BigInt(raw);
  if (input < -max || input > max || (input === zero && kind !== "opened")) return null;
  return kind === "shipped" ? -input : input;
}

export function StockForm({ kind, product, workspaceId, onPosted, close, restore }: {
  kind: MovementType; product: Product; workspaceId: string; onPosted: (movement: PostedMovement) => void;
  close: () => void; restore: (event: Event) => void;
}) {
  const title = stockActions[kind];
  const [raw, setRaw] = useState("");
  const [reason, setReason] = useState("");
  const [reference, setReference] = useState("");
  const [error, setError] = useState("");
  const [field, setField] = useState<"quantity" | "reason">();
  const [pending, setPending] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const running = useRef(false);
  const attempt = useRef<Attempt | null>(null);
  const quantityInput = useRef<HTMLInputElement>(null);
  const reasonInput = useRef<HTMLInputElement>(null);
  const delta = stockQuantity(raw.trim(), kind);
  const opening = kind === "opened";
  const needsReason = opening || kind === "adjusted";
  const preview = delta === null ? null
    : opening ? delta : product.on_hand === null ? null : BigInt(product.on_hand) + delta;
  const available = product.is_active && (opening ? product.on_hand === null : product.on_hand !== null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (running.current || !available) return;
    if (delta === null) {
      setField("quantity");
      setError(opening ? "Enter a non-negative whole quantity within the inventory limit."
        : "Enter a non-zero whole quantity within the inventory limit.");
      quantityInput.current?.focus();
      return;
    }
    if (needsReason && reason.trim().length < 8) {
      setField("reason");
      setError("Enter at least 8 characters to explain the opening count or correction.");
      reasonInput.current?.focus();
      return;
    }
    setField(undefined);
    setError("");
    running.current = true;
    setPending(true);
    let posted: PostedMovement | undefined;
    try {
      // The decimal text is validated with BigInt before conversion to a safe JSON integer.
      const quantity = Number(delta);
      const body = {
        base_unit: product.base_unit, transaction_reference: reference.trim() || null, reason: reason.trim() || null,
        ...(opening ? { quantity } : { movement_type: kind, quantity_delta: quantity }),
      };
      const content = JSON.stringify(body);
      if (attempt.current?.content !== content) attempt.current = await postingAttempt(content, workspaceId, product.id);
      posted = await catalog.postMovement(product.id, { ...body, idempotency_key: attempt.current.id });
      clearAttempt(attempt.current);
      attempt.current = null;
    } catch (failure) {
      const retrySame = !(failure instanceof InventoryApiError) || failure.status >= 500 || failure.status === 401;
      if (!retrySame && attempt.current) {
        clearAttempt(attempt.current);
        attempt.current = null;
      }
      setUncertain(retrySame && attempt.current !== null);
      setError(errorText(failure));
    } finally {
      running.current = false;
      setPending(false);
    }
    if (posted) onPosted(posted);
  }

  return <Dialog open onOpenChange={(open) => { if (!open && !running.current) close(); }}>
    <DialogContent className="inventory-dialog" title={title}
      description={`${product.name} · ${product.sku} · ${product.base_unit}`} closeDisabled={pending}
      onCloseAutoFocus={restore} onEscapeKeyDown={(event) => { if (running.current) event.preventDefault(); }}
      onPointerDownOutside={(event) => { if (running.current) event.preventDefault(); }}>
      <dl className="inventory-details inventory-stock-summary">
        <div><dt>Current stock</dt><dd>{product.on_hand === null ? "Unknown" : number.format(product.on_hand)}</dd></div>
        <div><dt>Estimated resulting stock</dt><dd>{preview !== null && preview >= zero && preview <= max
          ? number.format(preview) : "—"}</dd></div>
      </dl>
      <p className="inventory-description">Stock is checked again when you confirm. Corrections are recorded as separate movements.</p>
      {!available && <Alert tone="warning">{!product.is_active ? "This product is archived." : opening
        ? "Opening stock has already been established." : "Initialize stock before recording a movement."}</Alert>}
      <form className="inventory-form" onSubmit={submit} noValidate aria-busy={pending}>
        <Input ref={quantityInput} name="quantity" label={opening ? "Opening quantity" : kind === "adjusted" ? "Signed correction" : "Quantity"}
          inputMode={kind === "adjusted" ? "text" : "numeric"} maxLength={17} value={raw}
          required readOnly={pending || uncertain} error={field === "quantity" ? error : undefined}
          description={opening ? "Enter 0 when the count confirms no stock." : kind === "adjusted" ? "Use a minus sign to reduce stock." : "Enter whole base units."}
          onChange={(event) => { setRaw(event.target.value); if (field !== "reason") { setField(undefined); setError(""); } }} />
        <Input label="Transaction reference" name="reference" value={reference} maxLength={120}
          readOnly={pending || uncertain} onChange={(event) => setReference(event.target.value)} description="Optional document or count reference." />
        <div className="inventory-span">
          <Input ref={reasonInput} label={needsReason ? "Reason" : "Notes"} name="reason" value={reason} maxLength={1000}
            readOnly={pending || uncertain} required={needsReason} error={field === "reason" ? error : undefined}
            onChange={(event) => { setReason(event.target.value); if (field === "reason") { setField(undefined); setError(""); } }}
            description={needsReason ? "Describe the count or the reason for the correction." : "Optional supporting context."} />
        </div>
        {error && !field && <div className="inventory-span"><Alert tone="danger">{error}
          {uncertain && " The result is unconfirmed. Retry this movement with the same posting key or check History before recording another."}
        </Alert></div>}
        <div className="inventory-form-actions">
          <Button variant="secondary" disabled={pending} onClick={close}>{uncertain ? "Close" : "Cancel"}</Button>
          <Button type="submit" disabled={!available} loading={pending}>{uncertain ? "Retry movement" : confirmations[kind]}</Button>
        </div>
      </form>
    </DialogContent>
  </Dialog>;
}
