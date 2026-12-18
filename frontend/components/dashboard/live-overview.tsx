"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Building2, RefreshCw } from "lucide-react";
import { Button, buttonClassName } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/feedback";
import { request } from "@/components/inventory/client";
import { useRead } from "@/components/inventory/queries";
import { isDashboardOverview, type DashboardOverview } from "@/lib/dashboard-overview";
import { compactMetricFormat, formatMetricCount, type OverviewMetrics } from "@/lib/dashboard-metrics";
import { MetricCard } from "./metric-card";
import { InventoryHealth } from "./inventory-panels";
import { InventoryActivity } from "./operations-panels";
import { Overview } from "./overview";

const loadOverview = (_key: string, signal: AbortSignal) => request("dashboard/overview", isDashboardOverview, { signal });
const integer = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const compact = new Intl.NumberFormat("en-US", compactMetricFormat);

function StockMetric({ data, loading, error }: { data?: DashboardOverview; loading: boolean; error?: string }) {
  const definition = "Recorded stock on active products, grouped by their exact base unit. Incoming orders are excluded.";
  if (!data) return <MetricCard title="Stock on hand" definition={definition} loading={loading} error={error ? "Couldn’t load metric" : undefined} />;
  const total = data.active_products;
  const coverage = `${formatMetricCount(data.known_balances)} of ${formatMetricCount(total)} balances recorded`;
  const unit = data.stock_by_unit.length === 1 ? data.stock_by_unit[0] : undefined;
  if (total === 0) return <MetricCard title="Stock on hand" definition={definition} value={0} comparison="Empty active catalog" />;
  if (data.availability.stock === "unavailable") {
    return <MetricCard title="Stock on hand" definition={definition} missingLabel={coverage} />;
  }
  if (!unit) return <MetricCard title="Stock on hand" definition={definition} value="By unit" comparison={
    <div className="stock-unit-summary">
      <p>{coverage}</p>
      <details>
        <summary>Unit totals</summary>
        <dl>{data.stock_by_unit.map((entry) => <div key={entry.base_unit}>
          <dt>{entry.base_unit} ({entry.known_products.toLocaleString("en-US")}/{entry.products.toLocaleString("en-US")})</dt>
          <dd>{entry.on_hand === null ? "Unknown" : integer.format(BigInt(entry.on_hand))}</dd>
        </div>)}</dl>
      </details>
    </div>
  } />;
  // Unit totals are integer strings because even safe per-product counts can sum above MAX_SAFE_INTEGER.
  if (unit.on_hand === null) return <MetricCard title="Stock on hand" definition={definition} missingLabel={coverage} />;
  const quantity = BigInt(unit.on_hand);
  const exact = integer.format(quantity);
  return <MetricCard title="Stock on hand" definition={definition} value={quantity >= BigInt(100000) ? compact.format(quantity) : exact}
    valueLabel={`${exact} ${unit.base_unit}`} comparison={`${unit.base_unit} · ${coverage}`} />;
}

export function LiveOverview() {
  const [revision, setRevision] = useState(0);
  const response = useRead("", revision, loadOverview);
  const data = response?.data;
  const loading = !response;
  const error = response?.error;
  const refresh = () => setRevision((value) => value + 1);

  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible") setRevision((value) => value + 1);
    };
    const onRestore = (event: PageTransitionEvent) => {
      if (event.persisted) setRevision((value) => value + 1);
    };
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("pageshow", onRestore);
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("pageshow", onRestore);
    };
  }, []);

  const asOf = data?.snapshot_at.slice(0, 10) ?? "";
  const state = loading ? "loading" : "error";
  const values: OverviewMetrics = data ? {
    products: { status: "ready", current: { value: data.active_products, asOf } },
    low: { status: "ready", current: { value: data.availability.low_stock === "unavailable" ? null : data.low_stock, asOf } },
    orders: { status: "ready", current: { value: data.open_orders, asOf } },
  } : {
    products: { status: state }, low: { status: state }, orders: { status: state },
  };
  const lowNote = data ? `${formatMetricCount(data.active_products - data.health.unknown)} of ${formatMetricCount(data.active_products)} classified` : undefined;
  return <Overview values={values} metricNotes={{ low: data?.active_products === 0 ? "Empty active catalog" : lowNote }}
    stockCard={<StockMetric data={data} loading={loading} error={error} />}
    context={<>
      <span><Building2 size={15} aria-hidden /> Current workspace</span>
      {loading ? <span role="status">Loading overview…</span> : error
        ? <><StatusBadge tone="danger">Overview unavailable</StatusBadge><span role="alert">{error}</span></>
        : data && <>
          <StatusBadge tone="success">Current snapshot</StatusBadge>
          <span>As of <time dateTime={data.snapshot_at}>{data.snapshot_at.slice(0, 10)} {data.snapshot_at.slice(11, 16)} UTC</time></span>
        </>}
    </>}
    refreshControl={<Button variant="secondary" loading={loading} onClick={refresh}>
      <RefreshCw size={16} aria-hidden /> Refresh overview
    </Button>}
    healthPanel={<InventoryHealth summary={data ? { total: data.active_products, counts: data.health } : undefined}
      loading={loading} error={error} />}
    activityPanel={<InventoryActivity loading={loading} error={error} historyLink={
      <Link className={buttonClassName("ghost")} href="/dashboard/inventory?tab=history">View history</Link>
    } movements={data?.recent_movements.map((movement) => ({
      id: movement.id, product: { id: movement.product_id, name: movement.product_name, sku: movement.sku },
      type: movement.movement_type, quantity: movement.quantity_delta, baseUnit: movement.base_unit,
      occurredAt: movement.occurred_at, transactionReference: movement.transaction_reference ?? undefined,
      purchaseOrderReference: movement.purchase_order_reference ?? undefined,
      purchaseReceiptReference: movement.purchase_receipt_reference ?? undefined, reason: movement.reason ?? undefined,
    }))} />}
  />;
}
