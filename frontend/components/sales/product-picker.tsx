"use client";

import Link from "next/link";
import { useState } from "react";
import { Input, Select } from "@/components/ui/input";
import { Alert } from "@/components/ui/feedback";
import { Button } from "@/components/ui/button";
import { useRead } from "@/components/inventory/queries";
import type { Product } from "@/lib/inventory";
import { productsForSales } from "./client";

export type SalesProduct = Pick<Product, "id" | "name" | "sku" | "base_unit">;

export function ProductPicker({ value, onChange, optional = false, disabled = false, activeOnly = false }: {
  value: SalesProduct | null; onChange: (product: SalesProduct | null) => void; activeOnly?: boolean; optional?: boolean; disabled?: boolean;
}) {
  const [search, setSearch] = useState("");
  const [attempt, setAttempt] = useState(0);
  const result = useRead(new URLSearchParams({ q: search.slice(0, 160), status: activeOnly ? "active" : "all", page: "1", page_size: "100" }).toString(),
    attempt, productsForSales, 150);
  const items = result?.data?.items ?? [];
  const options = value && !items.some((p) => p.id === value.id) ? [value, ...items] : items;
  return <div className="sales-picker">
    <Input label="Find product" type="search" value={search} onChange={(e) => setSearch(e.target.value)} maxLength={160} disabled={disabled}
      placeholder="Name or SKU" />
    <Select label="Product" value={value?.id ?? ""} required={!optional} disabled={disabled || (!value && !result?.data)}
      description={result?.data && result.data.total > 100 ? "Narrow the search to find other products." : undefined}
      onChange={(e) => onChange(options.find((p) => p.id === e.target.value) ?? null)}>
      <option value="">{optional ? "All products" : "Choose a product"}</option>
      {options.map((p) => <option key={p.id} value={p.id}>{p.name} · {p.sku}</option>)}
    </Select>
    {!result && <p role="status" className="sales-note">Loading products…</p>}
    {result?.error && <Alert tone="danger">{result.error} <Button variant="secondary" onClick={() => setAttempt((v) => v + 1)}>Retry</Button></Alert>}
    {result?.data && !items.length && <p className="sales-note">No matching products. <Link className="underline" href="/dashboard/inventory">Manage inventory</Link></p>}
    {value && !activeOnly && <p className="sales-note">Base unit {value.base_unit} · Product ID <code className="sales-id">{value.id}</code></p>}
  </div>;
}
