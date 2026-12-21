"use client";

import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Alert } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/input";
import { errorText } from "@/components/inventory/client";
import { completedDate, coverageLabels, isBusinessDate, sourceLabels, type Sale, type SalesValues } from "@/lib/sales";
import { sales } from "./client";
import { ProductPicker, type SalesProduct } from "./product-picker";

export type DialogControls = { close: () => void; restore: (event: Event) => void };

export function SalesForm({ current, close, restore, onSaved }: DialogControls & {
  current?: Sale; onSaved: (notice: string) => void;
}) {
  const [product, setProduct] = useState<SalesProduct | null>(current ? {
    id: current.product_id, name: current.product_name, sku: current.sku, base_unit: current.base_unit,
  } : null);
  const [day, setDay] = useState(current?.business_date ?? completedDate);
  const [units, setUnits] = useState(current?.units_sold?.toString() ?? "");
  const [coverage, setCoverage] = useState<SalesValues["coverage_status"]>(current?.coverage_status ?? "complete");
  const [source, setSource] = useState<SalesValues["source_kind"]>(current?.source_kind ?? "customer_sales_report");
  const [reference, setReference] = useState(current?.reported_source_reference ?? "");
  const [attested, setAttested] = useState(false);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const attempt = useRef<{ content: string; key: string } | null>(null);
  const eligible = coverage === "complete" && source !== "unknown";
  const latest = completedDate();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy.current) return;
    if (!product || !isBusinessDate(day) || day > latest) return setError("Choose a product and completed UTC business date.");
    const quantity = units === "" ? null : Number(units);
    if (coverage === "complete" && quantity === null || quantity !== null && (!/^\d+$/.test(units) || !Number.isSafeInteger(quantity))) {
      return setError("Enter a valid nonnegative whole number. Complete coverage requires a quantity.");
    }
    if (current && !reason.trim()) return setError("Enter a correction reason.");
    const values: SalesValues = { base_unit: product.base_unit, units_sold: coverage === "unknown" ? null : quantity,
      coverage_status: coverage, source_kind: source, source_reference: reference.trim() || null, attested: eligible && attested };
    const content = JSON.stringify({ product: product.id, day, values, revision: current?.revision, reason: reason.trim() });
    if (attempt.current?.content !== content) attempt.current = { content, key: crypto.randomUUID() };
    const idempotency_key = attempt.current.key;
    busy.current = true;
    setPending(true);
    setError("");
    try {
      if (current) await sales.correct(product.id, day, { ...values, idempotency_key, expected_revision: current.revision, correction_reason: reason.trim() });
      else await sales.record({ ...values, product_id: product.id, business_date: day, idempotency_key });
      onSaved(current ? "Correction recorded. Previous revisions are retained." : "Daily sales recorded.");
    } catch (issue) {
      setError(errorText(issue));
    } finally {
      busy.current = false;
      setPending(false);
    }
  }

  return <Dialog open onOpenChange={(open) => { if (!open && !busy.current) close(); }}>
    <DialogContent className="inventory-dialog" title={current ? "Correct daily sales" : "Record daily sales"}
      description={current ? "Create a new revision. The previous observation and its provenance remain in history." : "Record customer sales for a completed UTC business date."}
      closeDisabled={pending} onCloseAutoFocus={restore} onEscapeKeyDown={(e) => { if (busy.current) e.preventDefault(); }}
      onPointerDownOutside={(e) => { if (busy.current) e.preventDefault(); }}>
      <form className="inventory-form" onSubmit={submit}>
        <div className="inventory-span">
          {current ? <p>{current.product_name} · {current.sku} · {current.base_unit}</p> :
            <ProductPicker value={product} onChange={setProduct} disabled={pending} />}
        </div>
        <Input label="Business date (UTC)" type="date" value={day} max={latest} required disabled={pending || !!current} onChange={(e) => setDay(e.target.value)} />
        <Select label="Coverage" value={coverage} disabled={pending} onChange={(e) => {
          const next = e.target.value as SalesValues["coverage_status"];
          setCoverage(next); setAttested(false); if (next === "unknown") setUnits("");
        }}>
          {Object.entries(coverageLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
        <Input label="Units sold" inputMode="numeric" value={units} required={coverage === "complete"}
          disabled={pending || coverage === "unknown"} onChange={(e) => setUnits(e.target.value)} description="Enter 0 explicitly when a complete day had no sales." />
        <Select label="Sales source" value={source} disabled={pending} onChange={(e) => {
          setSource(e.target.value as SalesValues["source_kind"]); setAttested(false);
        }}>
          {Object.entries(sourceLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
        <div className="inventory-span">
          <Input label="Source reference (optional)" value={reference} maxLength={256} disabled={pending} onChange={(e) => setReference(e.target.value)}
            description="Use a non-sensitive report or event batch identifier." />
        </div>
        <div className="inventory-span sales-attestation">
          <Checkbox label="I attest that these customer sales cover the complete UTC business date." checked={attested && eligible}
            disabled={pending || !eligible} onChange={(e) => setAttested(e.target.checked)} />
          <p className="sales-note">This records your attestation. StockPilot has no independent verification of the underlying sales. Missing days remain unknown.</p>
        </div>
        {current && <div className="inventory-span"><Input label="Correction reason" value={reason} required maxLength={1000}
          disabled={pending} onChange={(e) => setReason(e.target.value)} /></div>}
        {error && <Alert className="inventory-span" tone="danger">{error}</Alert>}
        <div className="inventory-form-actions">
          <Button variant="secondary" disabled={pending} onClick={close}>Cancel</Button>
          <Button type="submit" loading={pending} disabled={!product}>{current ? "Save correction" : "Save sales"}</Button>
        </div>
      </form>
    </DialogContent>
  </Dialog>;
}
