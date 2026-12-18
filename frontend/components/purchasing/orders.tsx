"use client";

import { useMemo, useRef, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { ClipboardList, Plus } from "lucide-react";
import { PageHeader } from "@/components/dashboard";
import { EmptyState, ErrorState } from "@/components/dashboard/states";
import { DataTable } from "@/components/data-table/data-table";
import { useRead, useTable } from "@/components/inventory/queries";
import { errorText } from "@/components/inventory/client";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { ConfirmDialog } from "@/components/ui/interactive/confirm-dialog";
import { ToastProvider, useToast } from "@/components/ui/toast";
import { orderStatuses, type Order, type OrderSummary, type Receipt } from "@/lib/purchasing";
import { purchasing } from "./client";
import { dateTime, OrderBadge, tableQuery } from "./shared";
import { OrderForm, ReceiptForm, useReceipts } from "./order-forms";

const statuses = [{ columnId: "status", label: "Order status", options: Object.entries(orderStatuses)
  .map(([value, label]) => ({ value, label })) }];

function ReceiptDetails({ receipt, order }: { receipt: Receipt; order: Order }) {
  return <Dialog>
    <DialogTrigger asChild><Button variant="ghost">View receipt</Button></DialogTrigger>
    <DialogContent className="inventory-dialog purchasing-dialog" title="Receipt details" description={order.reference}>
      <dl className="inventory-details">
        <div><dt>Posted (UTC)</dt><dd>{dateTime.format(new Date(receipt.created_at))}</dd></div>
        <div><dt>Reference</dt><dd>{receipt.reference ?? "—"}</dd></div>
        <div><dt>Recorded by</dt><dd>{receipt.actor_subject}</dd></div>
        <div><dt>Notes</dt><dd>{receipt.notes ?? "—"}</dd></div>
      </dl>
      <ul className="purchasing-lines">
        {receipt.items.map((item) => {
          const line = order.items.find((line) => line.id === item.order_item_id);
          return <li key={item.movement_id} className="purchasing-panel">
            <strong>{line?.product_name ?? "Order line"} · {item.quantity.toLocaleString("en-US")} {line?.base_unit}</strong>
            <p className="inventory-description">Stock movement {item.movement_id}</p>
          </li>;
        })}
      </ul>
    </DialogContent>
  </Dialog>;
}

function Receipts({ order, version, refresh }: { order: Order; version: number; refresh: () => void }) {
  const table = useReceipts(order.id, version);
  const columns = useMemo<ColumnDef<Receipt>[]>(() => [
    { id: "posted", header: "Posted (UTC)", cell: ({ row }) => dateTime.format(new Date(row.original.created_at)) },
    { accessorKey: "reference", header: "Reference", enableSorting: false, cell: ({ row }) => row.original.reference ?? "—" },
    { id: "status", header: "Order status after posting", cell: ({ row }) => <OrderBadge status={row.original.order_status_after} /> },
    { id: "details", header: "Details", enableHiding: false, cell: ({ row }) => <ReceiptDetails receipt={row.original} order={order} /> },
  ], [order]);
  return <section className="purchasing-subsection">
    <h3>Receipt history</h3>
    <DataTable label="Purchase receipts" searchLabel="Search receipt reference" columns={columns}
      getRowId={(row) => row.id} selectable={false} {...table} onRetry={refresh}
      emptyState={!table.server.query.globalFilter ? <EmptyState title="No receipts yet"
        description="Confirmed deliveries appear here and in Inventory History." /> : undefined} />
  </section>;
}

function OrderDetails({ order, version, refresh }: { order: Order; version: number; refresh: () => void }) {
  return <>
    <dl className="inventory-details purchasing-panel">
      {([["Supplier", order.supplier_name], ["Order date", order.order_date], ["Expected delivery", order.expected_delivery_date],
        ["Original order total", `${order.currency} ${order.total_cost}`], ["Notes", order.notes]] as const).map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value || "—"}</dd></div>)}
    </dl>
    <section className="purchasing-subsection">
      <h3>Order lines</h3>
      <ul className="purchasing-lines">{order.items.map((line) => <li className="purchasing-panel" key={line.id}>
        <strong>{line.product_name}</strong><p className="inventory-description">{line.sku} · {line.base_unit}</p>
        <dl className="inventory-details purchasing-line-quantities">
          {([["Ordered", line.ordered_quantity], ["Received", line.received_quantity], ["Cancelled", line.cancelled_quantity],
            ["Outstanding", line.outstanding_quantity]] as const).map(([label, count]) =>
            <div key={label}><dt>{label}</dt><dd>{count.toLocaleString("en-US")}</dd></div>)}
          <div><dt>Unit cost</dt><dd>{order.currency} {line.unit_cost}</dd></div>
          <div><dt>Line total</dt><dd>{order.currency} {line.line_total}</dd></div>
        </dl>
      </li>)}</ul>
    </section>
    <section className="purchasing-subsection">
      <h3>Order timeline (UTC)</h3>
      <p>Draft created {dateTime.format(new Date(order.created_at))}</p>
      {order.submitted_at && <p>Submitted {dateTime.format(new Date(order.submitted_at))}</p>}
      {order.cancelled_at && <p>Outstanding quantities cancelled {dateTime.format(new Date(order.cancelled_at))}</p>}
    </section>
    <Receipts key={order.id} order={order} version={version} refresh={refresh} />
  </>;
}

function OrdersContent() {
  const notify = useToast();
  const [version, setVersion] = useState(0);
  const [selected, setSelected] = useState<string>();
  const [edit, setEdit] = useState<Order | "add">();
  const [receiving, setReceiving] = useState<Order>();
  const [transition, setTransition] = useState<"submit" | "cancel">();
  const [failure, setFailure] = useState("");
  const focus = useRef<HTMLButtonElement>(null);
  const refresh = () => setVersion((revision) => revision + 1);
  const table = useTable((query) => tableQuery(query).toString(), version, purchasing.orders);
  const details = useRead(selected ?? null, version, purchasing.order, 0, true);
  const order = details?.data?.id === selected ? details?.data : undefined;
  const restore = (event: Event) => {
    event.preventDefault();
    requestAnimationFrame(() => focus.current?.focus());
  };
  const columns = useMemo<ColumnDef<OrderSummary>[]>(() => [
    { accessorKey: "reference", header: "Order reference", enableHiding: false, enableSorting: false, cell: ({ row }) =>
      <Button variant="ghost" onClick={() => setSelected(row.original.id)}>{row.original.reference}</Button> },
    { accessorKey: "supplier_name", header: "Supplier", enableSorting: false },
    { accessorKey: "status", header: "Status", enableSorting: false, cell: ({ row }) => <OrderBadge status={row.original.status} /> },
    { accessorKey: "order_date", header: "Order date", enableSorting: false },
    { accessorKey: "expected_delivery_date", header: "Expected delivery", enableSorting: false, cell: ({ row }) =>
      row.original.expected_delivery_date ?? "—" },
    { id: "total", header: "Original total", cell: ({ row }) => `${row.original.currency} ${row.original.total_cost}` },
  ], []);
  const openOrder = order?.status === "ordered" || order?.status === "partially_received";
  return <div className="inventory-workspace">
    <PageHeader title="Purchase Orders" description="Prepare orders, track outstanding quantities and post supplier deliveries." />
    {selected ? <>
      <div className="purchasing-actions">
        <Button variant="outline" ref={focus} onClick={() => setSelected(undefined)}>All purchase orders</Button>
        {order?.status === "draft" && <><Button variant="secondary" disabled={details?.pending} onClick={() => setEdit(order)}>Edit draft</Button>
          <Button disabled={details?.pending} onClick={() => { setFailure(""); setTransition("submit"); }}>Submit order</Button></>}
        {openOrder && <Button disabled={details?.pending} onClick={() => setReceiving(order)}>Receive delivery</Button>}
        {(openOrder || order?.status === "draft") && <Button variant="outline" disabled={details?.pending} onClick={() => {
          setFailure(""); setTransition("cancel");
        }}>Cancel outstanding</Button>}
        {details?.pending && <span className="inventory-description" role="status">Refreshing purchase order…</span>}
      </div>
      {details?.error ? <ErrorState title="Could not load purchase order" description={details.error}
        action={<Button variant="secondary" onClick={refresh}>Retry</Button>} /> :
        order ? <><div className="purchasing-actions"><h2 className="text-section">{order.reference}</h2><OrderBadge status={order.status} /></div>
          <OrderDetails key={order.id} order={order} version={version} refresh={refresh} /></>
          : <p role="status">Loading purchase order…</p>}
    </> : <>
      <div className="inventory-section-head"><p>Purchase orders are grouped by their current status.</p>
        <Button ref={focus} onClick={() => setEdit("add")}><Plus size={16} aria-hidden /> Create purchase order</Button>
      </div>
      <DataTable label="Purchase orders" columns={columns} getRowId={(row) => row.id} selectable={false} {...table}
        filters={statuses} onRetry={refresh}
        emptyState={!table.server.query.globalFilter && !table.server.query.columnFilters.length ? <EmptyState icon={<ClipboardList size={24} />}
          title="No purchase orders yet" description="Start a draft for an active supplier and add the quantities you intend to order."
          action={<Button onClick={() => setEdit("add")}>Create your first order</Button>} /> : undefined} />
    </>}
    {edit && <OrderForm order={edit === "add" ? undefined : edit} close={() => setEdit(undefined)} restore={restore}
      saved={(row) => { setSelected(row.id); refresh(); notify({ title: "Purchase order draft saved", tone: "success" }); }} />}
    {receiving && <ReceiptForm order={receiving} close={() => { setReceiving(undefined); refresh(); }} restore={restore}
      saved={() => { notify({ title: "Delivery posted to inventory", tone: "success" }); }} />}
    {transition && order && <ConfirmDialog open onOpenChange={(open) => { if (!open) setTransition(undefined); }} onCloseAutoFocus={restore}
      title={transition === "submit" ? "Submit purchase order" : "Cancel outstanding quantities"}
      description={transition === "submit"
        ? "Confirm this order and its agreed prices. Submit locks the draft for editing."
        : "Cancel the outstanding units. Previously received units and their stock movements are retained."}
      confirmLabel={transition === "submit" ? "Submit purchase order" : "Cancel outstanding quantities"}
      cancelLabel="Keep order open" destructive={transition === "cancel"} errorMessage={failure}
      onConfirm={async () => {
        try { await purchasing.changeOrder(order.id, transition); refresh();
          notify({ title: transition === "submit" ? "Purchase order submitted" : "Outstanding quantities cancelled", tone: "success" });
        } catch (error) { setFailure(errorText(error)); throw error; }
      }} />}
  </div>;
}

export function PurchaseOrdersWorkspace() {
  return <ToastProvider><OrdersContent /></ToastProvider>;
}
