"use client";

import { useRef, useState, type FormEvent, type ReactNode } from "react";
import type { DataTableQuery } from "@/components/data-table/types";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Alert, StatusBadge, type Tone } from "@/components/ui/feedback";
import { errorText, InventoryApiError } from "@/components/inventory/client";
import { orderStatuses, type OrderStatus } from "@/lib/purchasing";

export function tableQuery(query: DataTableQuery) {
  const params = new URLSearchParams({
    q: query.globalFilter.slice(0, 160), page: String(query.pagination.pageIndex + 1),
    page_size: String(query.pagination.pageSize),
  });
  for (const filter of query.columnFilters) if (typeof filter.value === "string" && filter.value) params.set(filter.id, filter.value);
  return params;
}

const tones: Record<OrderStatus, Tone> = {
  draft: "neutral", ordered: "info", partially_received: "warning", received: "success", cancelled: "neutral",
};

export function OrderBadge({ status }: { status: OrderStatus }) {
  return <StatusBadge tone={tones[status]}>{orderStatuses[status]}</StatusBadge>;
}

export function PurchasingDialog({ title, description, confirm, close, restore, save, children, lockOnUncertain = false }: {
  title: string; description: string; confirm: string; close: () => void; restore?: (event: Event) => void;
  save: (form: FormData) => Promise<void>; children: (disabled: boolean) => ReactNode; lockOnUncertain?: boolean;
}) {
  const busy = useRef(false);
  const values = useRef<FormData | null>(null);
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState("");
  const [uncertain, setUncertain] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy.current) return;
    const form = values.current ?? new FormData(event.currentTarget);
    busy.current = true;
    setPending(true);
    setFailure("");
    try {
      await save(form);
      close();
    } catch (error) {
      const unresolved = lockOnUncertain && (error instanceof TypeError ||
        error instanceof InventoryApiError && (error.status >= 500 || error.status === 401));
      values.current = unresolved ? form : null;
      setUncertain(unresolved);
      setFailure(errorText(error));
    } finally {
      busy.current = false;
      setPending(false);
    }
  }
  return <Dialog open onOpenChange={(open) => { if (!open && !busy.current) close(); }}>
    <DialogContent className="inventory-dialog purchasing-dialog" title={title} description={description}
      closeDisabled={pending} onCloseAutoFocus={restore}
      onEscapeKeyDown={(event) => { if (busy.current) event.preventDefault(); }}
      onPointerDownOutside={(event) => { if (busy.current) event.preventDefault(); }}>
      <form className="inventory-form" onSubmit={submit} aria-busy={pending}
        onChange={() => { if (failure && !uncertain) setFailure(""); }}>
        {children(pending || uncertain)}
        {failure && <div className="inventory-span"><Alert tone="danger">{failure}
          {uncertain && " Retry the same delivery or check receipt history before submitting a new one."}
        </Alert></div>}
        <div className="inventory-form-actions">
          <Button variant="secondary" onClick={close} disabled={pending}>{uncertain ? "Close" : "Cancel"}</Button>
          <Button type="submit" loading={pending}>{uncertain ? "Retry delivery" : confirm}</Button>
        </div>
      </form>
    </DialogContent>
  </Dialog>;
}

export const dateTime = new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", dateStyle: "medium", timeStyle: "short" });
