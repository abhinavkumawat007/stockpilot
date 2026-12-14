"use client";

import { useCallback, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { History } from "lucide-react";
import { DataTable } from "@/components/data-table/data-table";
import type { DataTableQuery } from "@/components/data-table/types";
import { EmptyState, ErrorState } from "@/components/dashboard/states";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { StatusBadge } from "@/components/ui/feedback";
import { Input } from "@/components/ui/input";
import { movementLabels, type MovementHistoryItem, type Product } from "@/lib/inventory";
import { catalog } from "./client";
import { useRead, useTable } from "./queries";

export type HistoryProduct = Pick<Product, "id" | "name" | "sku">;
const utc = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "medium", timeZone: "UTC" });
const timeLabel = (value: string) => utc.format(new Date(value)) + " UTC";
const signed = new Intl.NumberFormat("en-US", { signDisplay: "exceptZero" });
const units = new Intl.NumberFormat("en-US");
const quantityLabel = (item: MovementHistoryItem) => item.movement_type === "opened"
  ? units.format(item.quantity_delta) + " opening" : signed.format(item.quantity_delta);
const tone = { opened: "info", received: "success", shipped: "warning", adjusted: "neutral" } as const;
const filters = [{ columnId: "movement_type", label: "Movement type", options: Object.entries(movementLabels)
  .map(([value, label]) => ({ value, label })) }];
const value = (query: DataTableQuery, id: string) => String(query.columnFilters.find((filter) => filter.id === id)?.value ?? "");
const maxDay = "9999-12-30";

function historyQuery(query: DataTableQuery) {
  const from = value(query, "from");
  const through = value(query, "through");
  if (from > maxDay || through > maxDay || (from && through && from > through)) return null;
  const params = new URLSearchParams({
    page: String(query.pagination.pageIndex + 1), page_size: String(query.pagination.pageSize),
    q: query.globalFilter.slice(0, 160),
  });
  const type = value(query, "movement_type");
  if (type) params.set("movement_type", type);
  if (from) params.set("from_at", from + "T00:00:00Z");
  if (through) params.set("before_at", new Date(Date.parse(through + "T00:00:00Z") + 86_400_000).toISOString());
  return params.toString();
}

function MovementDetails({ item }: { item: MovementHistoryItem }) {
  const [attempt, retry] = useState(0);
  const response = useRead(item.id, attempt, catalog.movement);
  if (response?.error) return <ErrorState title="Could not load movement" description={response.error}
    action={<Button variant="secondary" onClick={() => retry((value) => value + 1)}>Retry</Button>} />;
  const data = response?.data;
  if (!data) return <p role="status" className="inventory-description">Loading movement…</p>;
  const fields = [
    ["SKU", data.sku], ["Movement", movementLabels[data.movement_type]], ["Base unit", data.base_unit],
    ["Quantity", quantityLabel(data)], ["Stock after posting", data.on_hand_after === null ? "Unknown" : units.format(data.on_hand_after)],
    ["Reference", data.transaction_reference ?? "—"], ["Occurred", timeLabel(data.occurred_at)], ["Posted", timeLabel(data.created_at)],
    ["Recorded by", data.actor_subject ?? "Unavailable"], ["Movement ID", data.id],
  ];
  return <>
    <dl className="inventory-details">{fields.map(([label, display]) => <div key={label}><dt>{label}</dt><dd>{display}</dd></div>)}</dl>
    <div className="inventory-description inventory-movement-notes"><strong>Supporting notes</strong>
      <p>{data.reason ?? "No notes recorded."}</p>
    </div>
  </>;
}

function MovementDetailsButton({ item }: { item: MovementHistoryItem }) {
  const [open, changeOpen] = useState(false);
  return <Dialog open={open} onOpenChange={changeOpen}>
    <DialogTrigger asChild><Button variant="ghost" aria-label={`View movement details for ${item.sku}`}>View details</Button></DialogTrigger>
    <DialogContent title="Movement details" description={item.product_name} className="inventory-dialog">
      {open && <MovementDetails item={item} />}
    </DialogContent>
  </Dialog>;
}

const columns: ColumnDef<MovementHistoryItem>[] = ([
  { accessorKey: "product_name", header: "Product", enableHiding: false,
    cell: ({ row }) => <div className="inventory-name"><strong>{row.original.product_name}</strong><span>{row.original.sku}</span></div> },
  { accessorKey: "movement_type", header: "Movement", cell: ({ row }) =>
    <StatusBadge tone={tone[row.original.movement_type]}>{movementLabels[row.original.movement_type]}</StatusBadge> },
  { accessorKey: "quantity_delta", header: "Quantity", cell: ({ row }) => quantityLabel(row.original) },
  { accessorKey: "occurred_at", header: "Occurred (UTC)", cell: ({ row }) => timeLabel(row.original.occurred_at) },
  { accessorKey: "transaction_reference", header: "Reference", cell: ({ row }) => row.original.transaction_reference ?? "—" },
  { id: "details", header: "Details", enableHiding: false, cell: ({ row }) => <MovementDetailsButton item={row.original} /> },
] satisfies ColumnDef<MovementHistoryItem>[]).map((column) => ({ ...column, enableSorting: false }));

export function MovementHistory({ product, version, refresh, clearProduct }: {
  product?: HistoryProduct; version: number; refresh: () => void; clearProduct: () => void;
}) {
  const load = useCallback((query: string, signal: AbortSignal) => catalog.movements(query, signal, product?.id), [product?.id]);
  const table = useTable(historyQuery, version, load);
  const query = table.server.query;
  const invalidRange = historyQuery(query) === null;
  const setDate = (id: string, date: string) => table.server.onQueryChange((previous) => ({
    ...previous, pagination: { ...previous.pagination, pageIndex: 0 },
    columnFilters: [...previous.columnFilters.filter((filter) => filter.id !== id), ...(date ? [{ id, value: date }] : [])],
  }));
  return <>
    <div className="inventory-section-head"><p>{product
      ? `Movements for ${product.name} · ${product.sku}` : "Review recorded stock changes. Dates and times use UTC."}</p>
      {product && <Button variant="secondary" onClick={clearProduct}>Show all products</Button>}
    </div>
    {table.data.length > 0 && !table.loading && <p className="inventory-scroll-hint">Scroll the table sideways for timestamps and details.</p>}
    <DataTable label="Stock movement history" searchLabel="Search product or SKU" columns={columns}
      getRowId={(row) => row.id} selectable={false} {...table} filters={filters} onRetry={invalidRange ? undefined : refresh}
      error={invalidRange ? "Enter a valid UTC date range with the start on or before the end." : table.error}
      toolbarControls={<>
        <Input label="Start date (UTC)" type="date" max={maxDay} value={value(query, "from")}
          onChange={(event) => setDate("from", event.target.value)} />
        <Input label="End date (UTC)" type="date" max={maxDay} value={value(query, "through")}
          error={invalidRange ? "Check the date range." : undefined}
          onChange={(event) => setDate("through", event.target.value)} />
      </>}
      emptyState={!query.globalFilter && !query.columnFilters.length
        ? <EmptyState icon={<History size={26} />} title="No stock movements yet"
          description="Opening counts and subsequent stock changes appear here after posting." /> : undefined} />
  </>;
}
