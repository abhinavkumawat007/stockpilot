"use client";

import type { ColumnDef } from "@tanstack/react-table";
import { useState } from "react";
import { SectionHeader } from "@/components/dashboard";
import { DataTable } from "@/components/data-table/data-table";
import type { TableFilter } from "@/components/data-table/types";
import { Card } from "@/components/ui/card";
import { StatusBadge, type Tone } from "@/components/ui/feedback";
import { Select } from "@/components/ui/input";

type StockStatus = "In stock" | "Low stock" | "Out of stock";
type InventoryRow = {
  sku: string;
  product: string;
  category: string;
  warehouse: string;
  units: number;
  status: StockStatus;
};

const sampleRows: InventoryRow[] = [
  { sku: "SP-104", product: "Packing tape", category: "Packaging", warehouse: "North", units: 84, status: "In stock" },
  { sku: "SP-105", product: "Shelf brackets", category: "Hardware", warehouse: "East", units: 12, status: "Low stock" },
  { sku: "SP-106", product: "Storage crate", category: "Storage", warehouse: "North", units: 48, status: "In stock" },
  { sku: "SP-107", product: "Shipping labels", category: "Packaging", warehouse: "West", units: 0, status: "Out of stock" },
  { sku: "SP-108", product: "Cable clips", category: "Hardware", warehouse: "East", units: 145, status: "In stock" },
  { sku: "SP-109", product: "Stacking bin", category: "Storage", warehouse: "South", units: 6, status: "Low stock" },
  { sku: "SP-110", product: "Bubble wrap", category: "Packaging", warehouse: "North", units: 63, status: "In stock" },
  { sku: "SP-111", product: "Machine screws", category: "Hardware", warehouse: "West", units: 0, status: "Out of stock" },
  { sku: "SP-112", product: "Divider tray", category: "Storage", warehouse: "East", units: 28, status: "In stock" },
  { sku: "SP-113", product: "Padded mailer", category: "Packaging", warehouse: "South", units: 9, status: "Low stock" },
  { sku: "SP-114", product: "Hex bolts", category: "Hardware", warehouse: "North", units: 72, status: "In stock" },
  { sku: "SP-115", product: "Parts drawer", category: "Storage", warehouse: "West", units: 16, status: "In stock" },
];
const emptyRows: InventoryRow[] = [];
const statusColor: Record<StockStatus, Tone> = { "In stock": "success", "Low stock": "warning", "Out of stock": "danger" };
const number = new Intl.NumberFormat("en-US");

const columns: ColumnDef<InventoryRow>[] = [
  { accessorKey: "sku", header: "SKU", cell: ({ row }) => <span className="font-mono text-muted-foreground">{row.original.sku}</span> },
  { accessorKey: "product", header: "Product", enableHiding: false,
    cell: ({ row }) => <strong>{row.original.product}</strong> },
  { accessorKey: "category", header: "Category", filterFn: "equalsString" },
  { accessorKey: "warehouse", header: "Warehouse" },
  { accessorKey: "units", header: "On hand",
    cell: ({ row }) => <span className="data-table-numeric">{number.format(row.original.units)}</span> },
  { accessorKey: "status", header: "Status", filterFn: "equalsString",
    cell: ({ row }) => <StatusBadge tone={statusColor[row.original.status]}>{row.original.status}</StatusBadge> },
];

function options(values: readonly string[]) {
  return values.map((label) => ({ value: label, label }));
}

const filters: TableFilter[] = [
  { columnId: "category", label: "Category", options: options(["Hardware", "Packaging", "Storage"]) },
  { columnId: "status", label: "Stock status", options: options(Object.keys(statusColor)) },
];

export function DataTableLab() {
  const [preview, setPreview] = useState("ready");
  return (
    <section className="data-table-lab" aria-label="Data Table Lab">
      <SectionHeader title="Data Table Lab" description="Sample inventory data for testing table interactions."
        actions={
          <Select label="Table preview" value={preview} onChange={(event) => setPreview(event.target.value)}>
            <option value="ready">Ready</option>
            <option value="loading">Loading</option>
            <option value="empty">Empty</option>
            <option value="error">Error</option>
          </Select>
        } />
      <Card>
        <DataTable label="Sample inventory" data={preview === "empty" ? emptyRows : sampleRows}
          columns={columns} filters={filters} pageSizes={[5, 10, 25]}
          getRowId={(row) => row.sku} getRowLabel={(row) => row.product}
          loading={preview === "loading"}
          error={preview === "error" ? "The sample inventory could not be loaded." : undefined}
          onRetry={() => setPreview("ready")} />
      </Card>
    </section>
  );
}
