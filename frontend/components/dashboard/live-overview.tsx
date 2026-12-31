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

function SetupGuide({ data }: { data: DashboardOverview }) {
  const missing = data.active_products - data.known_balances;
  const empty = data.active_products === 0;
  return <section className="setup-guide panel" aria-label="Workspace setup">
    <details>
      <summary>Workspace guide</summary>
      <p>Your account opens this workspace automatically. Use the same product throughout this guide. You can return here at any time.</p>
      <ol>
        <li><strong>Set up inventory</strong>
          <p>Create or choose a category, add a product and select Initialize stock from its actions. Leave stock unknown until you have a count. Enter zero only for a verified empty shelf.</p>
          <Link href="/dashboard/inventory">Manage inventory →</Link></li>
        <li><strong>Connect a supplier</strong>
          <p>Add a supplier, then choose Associate product to set lead time and minimum order quantity. Record purchase orders only when needed.</p>
          <Link href="/dashboard/suppliers">Set supplier terms →</Link>
          <Link href="/dashboard/purchase-orders">Review purchase orders →</Link></li>
        <li><strong>Check sales coverage</strong>
          <p>Record or import genuine daily customer sales. Select the product to check readiness. A forecast needs 28 consecutive complete, verified days.</p>
          <Link href="/dashboard/sales">Record sales →</Link>
          <Link href="/dashboard/forecasts">Review forecasts →</Link></li>
        <li><strong>Plan a reorder</strong>
          <p>Review the product checklist and approve a planning policy when its assumptions are true. Review the suggested quantity and compare scenarios without placing an order.</p>
          <Link href="/dashboard/replenishment">Explore replenishment →</Link></li>
      </ol>
    </details>
    {(empty || missing > 0) && <Link className="setup-next" href="/dashboard/inventory">
      {empty ? "Start with a category and product" : `Review unknown stock · ${formatMetricCount(missing)} ${missing === 1 ? "product" : "products"}`} →
    </Link>}
  </section>;
}

export function LiveOverview() {
  const [revision, setRevision] = useState(0);
  const [wakingUp, setWakingUp] = useState(false);
  const response = useRead("", revision, loadOverview);
  const data = response?.data;
  const loading = !response;
  const error = response?.error;
  const refresh = () => {
    setWakingUp(false);
    setRevision((value) => value + 1);
  };

  useEffect(() => {
    if (!loading) return;
    const timer = window.setTimeout(() => setWakingUp(true), 4000);
    return () => {
      window.clearTimeout(timer);
      setWakingUp(false);
    };
  }, [loading, revision]);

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
  return <Overview setup={data && <SetupGuide data={data} />} values={values} metricNotes={{ low: data?.active_products === 0 ? "Empty active catalog" : lowNote }}
    stockCard={<StockMetric data={data} loading={loading} error={error} />}
    context={<>
      <span><Building2 size={15} aria-hidden /> Current workspace</span>
      {loading ? <span role="status">{wakingUp
        ? "Waking up the backend… (free-tier cold start can take up to a minute)"
        : "Loading overview…"}</span> : error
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
