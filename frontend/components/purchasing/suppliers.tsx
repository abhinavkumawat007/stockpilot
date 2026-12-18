"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { Plus, Truck } from "lucide-react";
import { PageHeader } from "@/components/dashboard";
import { EmptyState, ErrorState } from "@/components/dashboard/states";
import { DataTable } from "@/components/data-table/data-table";
import { useRead, useTable } from "@/components/inventory/queries";
import { errorText } from "@/components/inventory/client";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/input";
import { ConfirmDialog } from "@/components/ui/interactive/confirm-dialog";
import { ToastProvider, useToast } from "@/components/ui/toast";
import { validUnitCost, wholeUnits, type Association, type Supplier, type SupplierInput, type Terms } from "@/lib/purchasing";
import { productOptions, purchasing } from "./client";
import { PurchasingDialog, tableQuery } from "./shared";

const status = [{ columnId: "status", label: "Supplier status", options: [
  { value: "active", label: "Active" }, { value: "archived", label: "Archived" },
] }];

function supplierQuery(query: Parameters<typeof tableQuery>[0]) {
  const params = tableQuery(query);
  const sort = query.sorting[0];
  if (sort) {
    params.set("sort_by", sort.id);
    params.set("sort_direction", sort.desc ? "desc" : "asc");
  }
  return params.toString();
}

const optional = (form: FormData, name: string) => String(form.get(name) ?? "").trim() || null;

function SupplierForm({ supplier, close, saved, restore }: {
  supplier?: Supplier; close: () => void; saved: (row: Supplier) => void; restore: (event: Event) => void;
}) {
  async function save(form: FormData) {
    const data: SupplierInput = {
      name: String(form.get("name")).trim(), contact_name: optional(form, "contact_name"),
      email: optional(form, "email"), phone: optional(form, "phone"),
      address: optional(form, "address"), notes: optional(form, "notes"),
    };
    if (!data.name) throw new Error("Enter a supplier name.");
    saved(await purchasing.saveSupplier(data, supplier?.id));
  }
  return <PurchasingDialog title={supplier ? "Edit supplier" : "Add supplier"} description="Keep supplier contacts with your inventory workspace."
    confirm="Save supplier" close={close} restore={restore} save={save}>
    {(disabled) => <>
      <Input label="Supplier name" name="name" defaultValue={supplier?.name} maxLength={160} required disabled={disabled} />
      <Input label="Contact name" name="contact_name" defaultValue={supplier?.contact_name ?? ""} maxLength={160} disabled={disabled} />
      <Input label="Email" name="email" type="email" defaultValue={supplier?.email ?? ""} maxLength={254} disabled={disabled} />
      <Input label="Phone" name="phone" type="tel" defaultValue={supplier?.phone ?? ""} maxLength={48} disabled={disabled} />
      <div className="inventory-span"><Input label="Address" name="address" defaultValue={supplier?.address ?? ""} maxLength={4000} disabled={disabled} /></div>
      <div className="inventory-span"><Input label="Notes" name="notes" defaultValue={supplier?.notes ?? ""} maxLength={4000} disabled={disabled} /></div>
    </>}
  </PurchasingDialog>;
}

function TermsForm({ supplier, terms, close, saved }: {
  supplier: Supplier; terms?: Association; close: () => void; saved: () => void;
}) {
  const [attempt, retry] = useState(0);
  const options = useRead(terms ? null : "", attempt, productOptions);
  async function save(form: FormData) {
    const productId = terms?.product_id ?? String(form.get("product") ?? "");
    const lead = optional(form, "lead");
    const minimum = wholeUnits(String(form.get("minimum") ?? ""));
    const days = lead === null ? null : wholeUnits(lead, 0);
    const cost = optional(form, "cost");
    const currency = optional(form, "currency");
    if (!productId || minimum === null) throw new Error("Choose a product and enter a positive whole minimum quantity.");
    if (lead !== null && (days === null || days > 3650)) throw new Error("Enter a whole lead time from 0 to 3650 days.");
    if (Boolean(cost) !== Boolean(currency) || cost && !validUnitCost(cost) || currency && !/^[A-Z]{3}$/.test(currency)) {
      throw new Error("Enter a valid decimal cost and a three-letter currency together, or leave both blank.");
    }
    const data: Terms = { supplier_reference: optional(form, "reference"), lead_time_days: days,
      minimum_order_quantity: minimum, unit_cost: cost, currency };
    await purchasing.saveTerms(supplier.id, productId, data);
    saved();
  }
  return <PurchasingDialog title={terms ? "Edit product terms" : "Associate product"} description={supplier.name}
    confirm="Save product terms" close={close} save={save}>
    {(disabled) => <>
      <div className="inventory-span">{terms ? <p className="inventory-description">{terms.product_name} · {terms.sku}</p> :
        options?.error ? <ErrorState title="Could not load products" description={options.error}
          action={<Button variant="secondary" onClick={() => retry((value) => value + 1)}>Retry</Button>} /> :
          <Select label="Product" name="product" disabled={disabled || !options?.data} required defaultValue=""
            description={options?.data ? "Choose an active product. Saving replaces any existing terms for this supplier." : "Loading active products…"}>
            <option value="">Select a product</option>
            {options?.data?.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.sku}</option>)}
          </Select>}</div>
      <Input label="Supplier product reference" name="reference" defaultValue={terms?.supplier_reference ?? ""} maxLength={120} disabled={disabled} />
      <Input label="Lead time in days" name="lead" defaultValue={terms?.lead_time_days ?? ""} inputMode="numeric"
        description="Leave blank when unknown." maxLength={4} disabled={disabled} />
      <Input label="Minimum order quantity" name="minimum" defaultValue={terms?.minimum_order_quantity ?? 1} inputMode="numeric"
        maxLength={16} required disabled={disabled} />
      <Input label="Purchasing unit cost" name="cost" defaultValue={terms?.unit_cost ?? ""} inputMode="decimal"
        maxLength={19} disabled={disabled} />
      <Input label="Currency" name="currency" defaultValue={terms?.currency ?? ""} maxLength={3} placeholder="USD" disabled={disabled} />
    </>}
  </PurchasingDialog>;
}

function SupplierDetails({ supplier, version, refresh, pending }: { supplier: Supplier; version: number; refresh: () => void; pending: boolean }) {
  const notify = useToast();
  const [edit, setEdit] = useState<Association | "add">();
  const [remove, setRemove] = useState<Association>();
  const [failure, setFailure] = useState("");
  const load = useCallback((query: string, signal: AbortSignal) => purchasing.associations(supplier.id, query, signal), [supplier.id]);
  const table = useTable((query) => tableQuery(query).toString(), version, load);
  const columns = useMemo<ColumnDef<Association>[]>(() => [
    { accessorKey: "product_name", header: "Product", enableSorting: false, cell: ({ row }) => <div className="inventory-name">
      <strong>{row.original.product_name}</strong><span>{row.original.sku}</span></div> },
    { accessorKey: "supplier_reference", header: "Supplier reference", enableSorting: false, cell: ({ row }) => row.original.supplier_reference ?? "—" },
    { accessorKey: "lead_time_days", header: "Lead time", enableSorting: false, cell: ({ row }) =>
      row.original.lead_time_days === null ? "Unknown" : row.original.lead_time_days + " days" },
    { accessorKey: "minimum_order_quantity", header: "Minimum units", enableSorting: false },
    { id: "cost", header: "Unit cost", cell: ({ row }) =>
      row.original.unit_cost === null ? "Unknown" : `${row.original.currency} ${row.original.unit_cost}` },
    { id: "actions", header: "Actions", enableHiding: false, cell: ({ row }) => <div className="purchasing-actions">
      {supplier.is_active && <Button variant="ghost" disabled={pending} onClick={() => setEdit(row.original)}>Edit terms</Button>}
      <Button variant="ghost" disabled={pending} onClick={() => { setRemove(row.original); setFailure(""); }}>Remove terms</Button>
    </div> },
  ], [supplier.is_active, pending]);
  return <>
    <dl className="inventory-details purchasing-panel">
      {([["Contact", supplier.contact_name], ["Email", supplier.email], ["Phone", supplier.phone],
        ["Address", supplier.address], ["Notes", supplier.notes]] as const).map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value || "—"}</dd></div>)}
    </dl>
    <div className="inventory-section-head"><h2>Product terms</h2>
      {supplier.is_active && <Button disabled={pending} onClick={() => setEdit("add")}><Plus size={16} aria-hidden /> Associate product</Button>}
    </div>
    <DataTable label="Supplier product terms" columns={columns} getRowId={(line) => line.product_id}
      {...table} selectable={false} onRetry={refresh} emptyState={!table.server.query.globalFilter ? <EmptyState
        title="No product terms yet" description="Associate products to record purchasing terms for this supplier." /> : undefined} />
    {edit && <TermsForm supplier={supplier} terms={edit === "add" ? undefined : edit}
      close={() => setEdit(undefined)} saved={() => { refresh(); notify({ title: "Product terms saved", tone: "success" }); }} />}
    {remove && <ConfirmDialog open onOpenChange={(open) => { if (!open) setRemove(undefined); }}
      title="Remove product terms" description={`Remove the terms for ${remove.product_name} from this supplier?`}
      confirmLabel="Remove terms" destructive errorMessage={failure} onConfirm={async () => {
        try { await purchasing.deleteTerms(supplier.id, remove.product_id); refresh(); notify({ title: "Product terms removed", tone: "success" }); }
        catch (error) { setFailure(errorText(error)); throw error; }
      }} />}
  </>;
}

function SuppliersContent() {
  const [version, setVersion] = useState(0);
  const [selected, setSelected] = useState<string>();
  const [form, setForm] = useState<Supplier | "add">();
  const [change, setChange] = useState<Supplier>();
  const [failure, setFailure] = useState("");
  const focus = useRef<HTMLButtonElement>(null);
  const notify = useToast();
  const table = useTable(supplierQuery, version, purchasing.suppliers);
  const details = useRead(selected ?? null, version, purchasing.supplier, 0, true);
  const supplier = details?.data?.id === selected ? details?.data : undefined;
  const refresh = () => setVersion((value) => value + 1);
  const columns = useMemo<ColumnDef<Supplier>[]>(() => [
    { accessorKey: "name", header: "Supplier", enableHiding: false, cell: ({ row }) =>
      <Button variant="ghost" onClick={() => setSelected(row.original.id)}>{row.original.name}</Button> },
    { accessorKey: "contact_name", header: "Contact", enableSorting: false, cell: ({ row }) => row.original.contact_name ?? "—" },
    { accessorKey: "email", header: "Email", enableSorting: false, cell: ({ row }) => row.original.email ?? "—" },
    { id: "status", accessorFn: (row) => row.is_active ? "active" : "archived", header: "Status", enableSorting: false,
      cell: ({ row }) => <StatusBadge tone={row.original.is_active ? "success" : "neutral"}>{row.original.is_active ? "Active" : "Archived"}</StatusBadge> },
  ], []);
  return <div className="inventory-workspace">
    <PageHeader title="Suppliers" description="Manage supplier contacts and purchasing terms for your products." />
    {selected ? <>
      <div className="purchasing-actions">
        <Button variant="outline" ref={focus} onClick={() => setSelected(undefined)}>All suppliers</Button>
        {supplier && <><Button variant="secondary" disabled={details?.pending} onClick={() => setForm(supplier)}>Edit supplier</Button>
          <Button variant="outline" disabled={details?.pending} onClick={() => { setFailure(""); setChange(supplier); }}>
            {supplier.is_active ? "Archive supplier" : "Restore supplier"}</Button></>}
        {details?.pending && <span className="inventory-description" role="status">Refreshing supplier…</span>}
      </div>
      {details?.error ? <ErrorState title="Could not load supplier" description={details.error}
        action={<Button variant="secondary" onClick={refresh}>Retry</Button>} /> :
        supplier ? <><div className="purchasing-actions"><h2 className="text-section">{supplier.name}</h2>
          <StatusBadge tone={supplier.is_active ? "success" : "neutral"}>{supplier.is_active ? "Active" : "Archived"}</StatusBadge></div>
          <SupplierDetails key={supplier.id} supplier={supplier} version={version} refresh={refresh} pending={!!details?.pending} /></>
          : <p role="status">Loading supplier…</p>}
    </> : <>
      <div className="inventory-section-head"><p>Review active and archived suppliers in this workspace.</p>
        <Button ref={focus} onClick={() => setForm("add")}><Plus size={16} aria-hidden /> Add supplier</Button>
      </div>
      <DataTable label="Suppliers" columns={columns} getRowId={(row) => row.id} selectable={false}
        {...table} filters={status} onRetry={refresh}
        emptyState={!table.server.query.globalFilter && !table.server.query.columnFilters.length
          ? <EmptyState icon={<Truck size={24} />} title="No suppliers yet" description="Create a supplier to record contacts and product terms."
            action={<Button onClick={() => setForm("add")}>Add your first supplier</Button>} /> : undefined} />
    </>}
    {form && <SupplierForm supplier={form === "add" ? undefined : form} close={() => setForm(undefined)}
      restore={(event) => { event.preventDefault(); requestAnimationFrame(() => focus.current?.focus()); }}
      saved={(row) => { setSelected(row.id); refresh(); notify({ title: "Supplier saved", tone: "success" }); }} />}
    {change && <ConfirmDialog open onOpenChange={(open) => { if (!open) setChange(undefined); }}
      onCloseAutoFocus={(event) => { event.preventDefault(); requestAnimationFrame(() => focus.current?.focus()); }}
      title={change.is_active ? "Archive supplier" : "Restore supplier"}
      description={change.is_active ? "Existing order history is retained. New orders require an active supplier." : "Make this supplier available for new orders."}
      confirmLabel={change.is_active ? "Archive supplier" : "Restore supplier"} destructive={change.is_active}
      errorMessage={failure} onConfirm={async () => {
        try { await purchasing.supplierStatus(change.id, !change.is_active); refresh(); notify({ title: change.is_active ? "Supplier archived" : "Supplier restored", tone: "success" }); }
        catch (error) { setFailure(errorText(error)); throw error; }
      }} />}
  </div>;
}

export function SuppliersWorkspace() {
  return <ToastProvider><SuppliersContent /></ToastProvider>;
}
