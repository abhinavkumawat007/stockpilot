"use client";

import Link from "next/link";
import { useCallback, useMemo, useRef, useState } from "react";
import { CalendarDays, Plus, Upload } from "lucide-react";
import type { ColumnDef } from "@tanstack/react-table";
import { PageHeader, SectionHeader } from "@/components/dashboard";
import { EmptyState, ErrorState } from "@/components/dashboard/states";
import { DataTable } from "@/components/data-table/data-table";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Alert, StatusBadge } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { useRead, useTable } from "@/components/inventory/queries";
import { reasons, completedDate, coverageLabels, provenanceLabels, sourceLabels, type Sale } from "@/lib/sales";
import { sales } from "./client";
import { ProductPicker, type SalesProduct } from "./product-picker";
import { SalesForm, type DialogControls } from "./forms";
import { ImportDialog } from "./import-dialog";

const number = new Intl.NumberFormat("en-US");
const units = (row: Sale) => row.units_sold === null ? "Unknown" : `${number.format(row.units_sold)} ${row.base_unit}`;
const key = (row: Sale) => `${row.product_id}/${row.business_date}`;
function Provenance({ row }: { row: Sale }) {
  return <StatusBadge tone={row.provenance === "unverified" ? "warning" : "info"}>{provenanceLabels[row.provenance]}</StatusBadge>;
}

function ReadinessPanel({ product, version }: { product: SalesProduct | null; version: number }) {
  const [origin, setOrigin] = useState(completedDate);
  const [retry, setRetry] = useState(0);
  const query = product && origin ? new URLSearchParams({ product_id: product.id, forecast_origin: origin }).toString() : null;
  const result = useRead(query, version + retry, sales.readiness);
  return <section className="sales-surface" aria-label="Forecast readiness">
    <SectionHeader title="Forecast readiness" description="28 consecutive eligible daily observations are required before a forecast can be requested." />
    <Input label="Readiness origin (UTC)" type="date" max={completedDate()} value={origin}
      onChange={(e) => setOrigin(e.target.value)} disabled={!product} />
    {!product ? <p className="sales-note">Select a product to check its sales coverage.</p> :
      !origin ? <p className="sales-note">Choose a completed UTC business date.</p> :
      result?.error ? <Alert tone="danger">{result.error} <Button variant="secondary" onClick={() => setRetry((v) => v + 1)}>Retry</Button></Alert> :
      !result?.data ? <p role="status" className="sales-note">Checking sales coverage…</p> :
        <div className="sales-readiness">
          <StatusBadge tone={result.data.status === "ready" ? "success" : "warning"}>
            {result.data.status === "ready" ? "Ready" : "Insufficient data"}
          </StatusBadge>
          <dl className="sales-counts">{[
            ["Eligible days", `${result.data.verified_days}/28`], ["User-attested", result.data.user_attested_days],
            ["Recorded verification", result.data.recorded_verification_days], ["Missing", result.data.missing_days],
            ["Incomplete", result.data.incomplete_days], ["Unverified", result.data.unverified_days],
            ["Unit mismatch", result.data.unit_mismatch_days], ["Invalid", result.data.invalid_days],
          ].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
          {result.data.reason_codes.length > 0 && <ul className="sales-note">{result.data.reason_codes.map((reason) => <li key={reason}>{reasons[reason] ?? "Review the sales observations."}</li>)}</ul>}
          {result.data.status === "ready" ?
            <Link className="sales-note underline" href="/dashboard/forecasts">Open Demand Forecasting and select the same product and date →</Link> :
            <p className="sales-note">Review the flagged days and correct the sales history. Only record zero when you verified there were no sales.</p>}
        </div>}
  </section>;
}

function ImportDetails({ id }: { id: string }) {
  const [attempt, retry] = useState(0);
  const result = useRead(id, attempt, sales.importDetail);
  return result?.data ? <dl className="inventory-details">
    <div><dt>Import file</dt><dd>{result.data.filename}</dd></div>
    <div><dt>Imported</dt><dd>{result.data.created_at}</dd></div>
    <div><dt>New / identical rows</dt><dd>{result.data.created_count} / {result.data.identical_count}</dd></div>
    <div><dt>Content SHA-256</dt><dd>{result.data.content_sha256}</dd></div>
  </dl> : result?.error ? <Alert tone="danger">{result.error} <Button variant="secondary" onClick={() => retry((v) => v + 1)}>Retry</Button></Alert>
    : <p role="status" className="sales-note">Loading import provenance…</p>;
}

function RevisionHistory({ row, close, restore, correct, version }: DialogControls & {
  row: Sale; correct: (row: Sale) => void; version: number;
}) {
  const [page, setPage] = useState(1);
  const [attempt, retry] = useState(0);
  const result = useRead(`${key(row)}/revisions?page=${page}&page_size=25`, version + attempt, sales.revisions);
  const switching = useRef(false);
  return <Dialog open onOpenChange={(open) => { if (!open) close(); }}>
    <DialogContent title="Sales revision history" description={`${row.product_name} · ${row.sku} · ${row.business_date} UTC`}
      className="inventory-dialog" onCloseAutoFocus={(e) => { if (switching.current) e.preventDefault(); else restore(e); }}>
      <div className="sales-dialog-stack">
        {result?.error ? <ErrorState title="Could not load revisions" description={result.error}
          action={<Button variant="secondary" onClick={() => retry((v) => v + 1)}>Retry</Button>} /> :
          !result?.data ? <p role="status">Loading revisions…</p> : <>
            <p className="sales-note">The newest revision determines sales coverage. All previous revisions are retained.</p>
            {page === 1 && result.data.items[0] && <div><Button onClick={() => {
              switching.current = true; const latest = result.data?.items[0];
              if (latest) correct(latest);
            }}>Correct current observation</Button></div>}
            {result.data.items.map((revision, index) => <details key={revision.revision} className="sales-revision" open={index === 0}>
              <summary>Revision {revision.revision} {page === 1 && index === 0 ? "· Current" : ""} · {units(revision)}</summary>
              <dl className="inventory-details">
                {[
                  ["Coverage", coverageLabels[revision.coverage_status]], ["Provenance", provenanceLabels[revision.provenance]],
                  ["Source", sourceLabels[revision.source_kind]], ["Source reference", revision.reported_source_reference ?? "None supplied"],
                  ["Internal reference", revision.source_reference ?? "Unavailable"], ["Ingestion", revision.ingestion_method ?? "Legacy record"],
                  ["Recorded at", revision.created_at], ["Recorded by", revision.recorded_by_subject ?? "Unavailable"],
                  ["Verification actor", revision.verified_by_subject ?? "None"], ["Verification time", revision.verified_at ?? "None"],
                  ["Correction reason", revision.correction_reason ?? "Initial observation"], ["Prior revision", revision.previous_revision ?? "None"],
                  ["Import batch", revision.import_id ?? "None"], ["CSV row", revision.import_row ?? "—"],
                ].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
              </dl>
              {revision.import_id && <ImportDetails id={revision.import_id} />}
            </details>)}
            <div className="inventory-form-actions">
              <Button variant="secondary" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>Previous revisions</Button>
              <Button variant="secondary" disabled={page * 25 >= result.data.total} onClick={() => setPage((p) => p + 1)}>Next revisions</Button>
            </div>
          </>}
      </div>
    </DialogContent>
  </Dialog>;
}

type Choice = { kind: "record" | "import" } | { kind: "history" | "correct"; row: Sale };

export function SalesWorkspace() {
  const [version, setVersion] = useState(0);
  const [product, setProduct] = useState<SalesProduct | null>(null);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [choice, setChoice] = useState<Choice>();
  const [notice, setNotice] = useState("");
  const trigger = useRef<HTMLElement | null>(null);
  const fallback = useRef<HTMLButtonElement>(null);
  const open = useCallback((next: Choice, element: HTMLElement) => { trigger.current = element; setChoice(next); }, []);
  const restore = useCallback((e: Event) => {
    e.preventDefault();
    requestAnimationFrame(() => (trigger.current?.isConnected ? trigger.current : fallback.current)?.focus({ preventScroll: true }));
  }, []);
  const validRange = !from || !to || from <= to;
  const table = useTable((query) => {
    if (!validRange) return null;
    const params = new URLSearchParams({ page: String(query.pagination.pageIndex + 1), page_size: String(query.pagination.pageSize), q: query.globalFilter.slice(0, 160) });
    if (product) params.set("product_id", product.id);
    if (from) params.set("from_date", from);
    if (to) params.set("to_date", to);
    return params.toString();
  }, version, sales.list);
  const columns = useMemo<ColumnDef<Sale>[]>(() => [
    { accessorKey: "business_date", header: "UTC date", enableSorting: false, enableHiding: false },
    { accessorKey: "product_name", header: "Product", enableSorting: false, enableHiding: false,
      cell: ({ row }) => <div className="inventory-name"><strong>{row.original.product_name}</strong><span>{row.original.sku}</span></div> },
    { id: "quantity", header: "Units sold", enableSorting: false, cell: ({ row }) => units(row.original) },
    { id: "coverage", header: "Coverage", enableSorting: false, cell: ({ row }) =>
      <StatusBadge tone={row.original.coverage_status === "complete" ? "success" : "warning"}>{coverageLabels[row.original.coverage_status]}</StatusBadge> },
    { id: "source", header: "Source", enableSorting: false, cell: ({ row }) => <div className="inventory-name">{sourceLabels[row.original.source_kind]}<Provenance row={row.original} /></div> },
    { accessorKey: "revision", header: "Revision", enableSorting: false, cell: ({ row }) =>
      <Button variant="outline" onClick={(e) => open({ kind: "history", row: row.original }, e.currentTarget)}>View revisions ({row.original.revision})</Button> },
  ], [open]);
  const refresh = () => setVersion((v) => v + 1);
  const resetPage = () => table.server.onQueryChange((q) => ({ ...q, pagination: { ...q.pagination, pageIndex: 0 } }));
  const close = () => setChoice(undefined);
  const saved = (message: string) => { setNotice(message); close(); refresh(); };

  return <div className="inventory-workspace sales-workspace">
    <PageHeader title="Sales History" description="Record and review customer sales, coverage and source provenance." actions={<>
      <Button ref={fallback} onClick={(e) => open({ kind: "record" }, e.currentTarget)}><Plus size={17} aria-hidden /> Record sales</Button>
      <Button variant="secondary" onClick={(e) => open({ kind: "import" }, e.currentTarget)}><Upload size={17} aria-hidden /> Import CSV</Button>
    </>} />
    {notice && <Alert tone="success">{notice}</Alert>}
    <p className="sales-note">Sales history is independent of stock movements. Record explicit zero sales for known days. Missing dates and unknown quantities remain unknown.</p>
    <div className="sales-overview">
      <section className="sales-surface" aria-label="Sales filters">
        <SectionHeader title="History filters" description="Select a product and historical date range. All dates are UTC." />
        <ProductPicker value={product} onChange={(p) => { setProduct(p); resetPage(); }} optional />
        <div className="sales-dates">
          <Input label="From date" type="date" value={from} onChange={(e) => { setFrom(e.target.value); resetPage(); }} />
          <Input label="To date" type="date" value={to} error={!validRange ? "Choose an end date on or after the start date." : undefined}
            onChange={(e) => { setTo(e.target.value); resetPage(); }} />
        </div>
        <div><Button variant="ghost" onClick={() => { setProduct(null); setFrom(""); setTo(""); resetPage(); }}>Clear filters</Button></div>
      </section>
      <ReadinessPanel product={product} version={version} />
    </div>
    <DataTable label="Daily sales observations" columns={columns} getRowId={key} selectable={false} {...table}
      error={!validRange ? "Choose a valid date range." : table.error} searchLabel="Search sales products" onRetry={refresh}
      emptyState={<EmptyState icon={<CalendarDays size={26} aria-hidden />} title="No sales observations"
        description="No observations match this view. Record daily customer sales or import a CSV." />} />
    {choice?.kind === "record" && <SalesForm close={close} restore={restore} onSaved={saved} />}
    {choice?.kind === "import" && <ImportDialog close={close} restore={restore} onSaved={saved} />}
    {choice?.kind === "history" && <RevisionHistory row={choice.row} close={close} restore={restore} version={version}
      correct={(row) => setChoice({ kind: "correct", row })} />}
    {choice?.kind === "correct" && <SalesForm current={choice.row} close={close} restore={restore} onSaved={saved} />}
  </div>;
}
