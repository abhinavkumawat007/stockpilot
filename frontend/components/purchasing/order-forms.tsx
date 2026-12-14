"use client";

import { useRef, useState } from "react";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Alert } from "@/components/ui/feedback";
import { useRead, useTable } from "@/components/inventory/queries";
import { InventoryApiError } from "@/components/inventory/client";
import { clearAttempt, postingAttempt, type PostingAttempt } from "@/components/inventory/posting-attempt";
import { draftTotal, validUnitCost, wholeUnits, type Order, type ReceiptInput } from "@/lib/purchasing";
import { productOptions, purchasing, supplierOptions } from "./client";
import { PurchasingDialog, tableQuery } from "./shared";

type DraftLine = { key: number; product: string; quantity: string; price: string };

export function OrderForm({ order, close, saved, restore }: {
  order?: Order; close: () => void; saved: (order: Order) => void; restore: (event: Event) => void;
}) {
  const [version, retry] = useState(0);
  const suppliers = useRead("", version, supplierOptions);
  const products = useRead("", version, productOptions);
  const optionsError = suppliers?.error ?? products?.error;
  const [supplierId, setSupplierId] = useState(order?.supplier_id ?? "");
  const [currency, setCurrency] = useState(order?.currency ?? "");
  const [lines, setLines] = useState<DraftLine[]>(() => order?.items.map((line, key) => ({
    key, product: line.product_id, quantity: String(line.ordered_quantity), price: line.unit_cost,
  })) ?? [{ key: 0, product: "", quantity: "1", price: "" }]);
  const nextKey = useRef(lines.length);
  const total = draftTotal(lines);
  function edit(key: number, update: Partial<DraftLine>) {
    setLines((previous) => previous.map((line) => line.key === key ? { ...line, ...update } : line));
  }
  async function save(form: FormData) {
    if (!suppliers?.data || !products?.data) throw new Error("Wait for the supplier and product lists.");
    const reference = String(form.get("reference") ?? "").trim();
    const orderDate = String(form.get("order_date") ?? "");
    const delivery = String(form.get("delivery") ?? "") || null;
    if (!supplierId || !reference || !orderDate || !/^[A-Z]{3}$/.test(currency)) {
      throw new Error("Enter a supplier, reference, order date and three-letter currency.");
    }
    if (delivery && delivery < orderDate) throw new Error("Expected delivery must be on or after the order date.");
    const items = lines.map((line) => {
      const quantity = wholeUnits(line.quantity);
      if (!line.product || quantity === null || !validUnitCost(line.price)) {
        throw new Error("Each line needs a product, a positive whole quantity and an exact decimal unit cost.");
      }
      return { product_id: line.product, ordered_quantity: quantity, unit_cost: line.price };
    });
    saved(await purchasing.saveOrder({
      supplier_id: supplierId, reference, currency, order_date: orderDate, expected_delivery_date: delivery,
      notes: String(form.get("notes") ?? "").trim() || null, items,
    }, order?.id));
  }
  return <PurchasingDialog title={order ? "Edit purchase order" : "Create purchase order"}
    description="Save a draft with agreed prices in one currency. Stock is recorded when a delivery is received."
    confirm="Save draft" close={close} restore={restore} save={save}>
    {(disabled) => <>
      {optionsError && <div className="inventory-span"><Alert tone="danger">{optionsError}</Alert>
        <Button variant="secondary" onClick={() => retry((value) => value + 1)}>Retry options</Button></div>}
      <Select label="Supplier" name="supplier" required value={supplierId} onChange={(event) => setSupplierId(event.target.value)}
        disabled={disabled || !suppliers?.data}>
        <option value="">{suppliers?.data ? "Choose a supplier" : "Loading suppliers…"}</option>
        {order && suppliers?.data && !suppliers.data.some((supplier) => supplier.id === order.supplier_id) &&
          <option value={order.supplier_id} disabled>{order.supplier_name} (archived)</option>}
        {suppliers?.data?.map((supplier) => <option value={supplier.id} key={supplier.id}>{supplier.name}</option>)}
      </Select>
      <Input label="Order reference" name="reference" defaultValue={order?.reference ?? ""} maxLength={120} required disabled={disabled} />
      <Input label="Order date" name="order_date" type="date" required defaultValue={order?.order_date ?? new Date().toISOString().slice(0, 10)} disabled={disabled} />
      <Input label="Expected delivery date" name="delivery" type="date" defaultValue={order?.expected_delivery_date ?? ""} disabled={disabled} />
      <Input label="Currency" name="currency" placeholder="USD" value={currency} onChange={(event) => setCurrency(event.target.value.toUpperCase())}
        disabled={disabled} required maxLength={3} pattern="[A-Z]{3}" />
      <Input label="Notes" name="notes" defaultValue={order?.notes ?? ""} maxLength={4000} disabled={disabled} />
      <div className="inventory-span purchasing-lines">
        <h3>Order lines</h3>
        {lines.map((line, index) => <fieldset key={line.key} className="purchasing-line">
          <legend>Line {index + 1}</legend>
          <Select label="Product" value={line.product} disabled={disabled || !products?.data} required
            onChange={(event) => edit(line.key, { product: event.target.value })}>
            <option value="">{products?.data ? "Choose a product" : "Loading products…"}</option>
            {line.product && products?.data && !products.data.some((item) => item.id === line.product) &&
              <option value={line.product} disabled>{order?.items.find((item) => item.product_id === line.product)?.product_name} (archived)</option>}
            {products?.data?.filter((item) => item.id === line.product || !lines.some((other) => other.product === item.id))
              .map((item) => <option value={item.id} key={item.id}>{item.name} · {item.sku}</option>)}
          </Select>
          <Input label="Ordered quantity" inputMode="numeric" maxLength={16} value={line.quantity} required
            onChange={(event) => edit(line.key, { quantity: event.target.value })} disabled={disabled} />
          <Input label="Unit cost" inputMode="decimal" maxLength={19} value={line.price} required
            onChange={(event) => edit(line.key, { price: event.target.value })} disabled={disabled} />
          <Button variant="ghost" disabled={disabled || lines.length === 1} aria-label={`Remove line ${index + 1}`}
            onClick={() => setLines((prior) => prior.filter((item) => item.key !== line.key))}>Remove</Button>
        </fieldset>)}
        <div className="purchasing-summary">
          <Button variant="secondary" disabled={disabled || lines.length >= 50} onClick={() => {
            const key = nextKey.current++;
            setLines((prior) => [...prior, { key, product: "", quantity: "1", price: "" }]);
          }}><Plus size={16} aria-hidden /> Add line</Button>
          <p>Order total <strong>{total === null || !/^[A-Z]{3}$/.test(currency) ? "—" : currency + " " + total}</strong></p>
        </div>
      </div>
    </>}
  </PurchasingDialog>;
}

export function ReceiptForm({ order, close, saved, restore }: {
  order: Order; close: () => void; saved: () => void; restore: (event: Event) => void;
}) {
  const attempt = useRef<PostingAttempt | null>(null);
  const outstanding = order.items.filter((line) => line.outstanding_quantity > 0);
  async function save(form: FormData) {
    const items: ReceiptInput["items"] = [];
    for (const line of outstanding) {
      const raw = String(form.get(line.id) ?? "").trim();
      if (!raw) continue;
      const quantity = wholeUnits(raw);
      if (quantity === null) throw new Error("Enter a positive whole quantity for each line being received.");
      items.push({ order_item_id: line.id, quantity });
    }
    if (!items.length) throw new Error("Enter a quantity for at least one line.");
    items.sort((a, b) => a.order_item_id.localeCompare(b.order_item_id));
    const payload = { items, reference: String(form.get("reference") ?? "").trim() || null,
      notes: String(form.get("notes") ?? "").trim() || null };
    const content = JSON.stringify(payload);
    if (attempt.current?.content !== content) attempt.current = await postingAttempt(content, `purchase-receipt:${order.id}`);
    try {
      await purchasing.receive(order.id, { ...payload, idempotency_key: attempt.current.id });
    } catch (error) {
      if (error instanceof InventoryApiError && error.status < 500 && error.status !== 401) {
        clearAttempt(attempt.current);
        attempt.current = null;
      }
      throw error;
    }
    clearAttempt(attempt.current);
    saved();
  }
  return <PurchasingDialog title="Receive delivery" description={`${order.reference}. Leave lines blank if they did not arrive.`}
    confirm="Confirm delivery" close={close} restore={restore} save={save} lockOnUncertain>
    {(disabled) => <>
      <Input label="Delivery reference" name="reference" maxLength={120} disabled={disabled} />
      <Input label="Delivery notes" name="notes" maxLength={4000} disabled={disabled} />
      <div className="inventory-span purchasing-lines">
        {outstanding.map((line) => <Input key={line.id} label={`Quantity received for ${line.sku}`} name={line.id} maxLength={16}
          inputMode="numeric" disabled={disabled}
          description={`${line.product_name} · ${line.outstanding_quantity.toLocaleString("en-US")} ${line.base_unit} outstanding`} />)}
      </div>
    </>}
  </PurchasingDialog>;
}

export function useReceipts(orderId: string, revision: number) {
  // The parent keys this view by order, so the request scope stays stable for its lifetime.
  const [load] = useState(() => (query: string, signal: AbortSignal) => purchasing.receipts(orderId, query, signal));
  return useTable((query) => tableQuery(query).toString(), revision, load);
}
