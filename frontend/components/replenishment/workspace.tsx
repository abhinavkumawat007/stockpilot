"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Boxes, CalendarRange, ListChecks, RefreshCw, Truck } from "lucide-react";
import { ChartCard, ErrorState, PageHeader } from "@/components/dashboard";
import { Button } from "@/components/ui/button";
import { Alert, StatusBadge } from "@/components/ui/feedback";
import { catalog } from "@/components/inventory/client";
import { planning } from "@/components/inventory/planning";
import { useRead } from "@/components/inventory/queries";
import { ProductPicker, type SalesProduct } from "@/components/sales/product-picker";
import type { Exposure } from "@/lib/exposure";
import { isId } from "@/lib/inventory";
import { PolicyEditor } from "./policy";
import { Decision, Readiness, Summary, Supply } from "./evidence";
import { CoverageChart, DailyTable } from "./coverage";
import { Studio, Comparison } from "./studio";

function Start() {
  return <section className="panel plan-start">
    <span className="eyebrow">Planning inputs</span>
    <h2>Choose a product to review its coverage</h2>
    <p>Start with a recorded stock count, 28 verified sales days and an approved supplier policy.</p>
    <div className="plan-steps">
      <Link href="/dashboard/inventory"><Boxes/>Inventory<ArrowRight/></Link>
      <Link href="/dashboard/sales"><CalendarRange/>Sales History<ArrowRight/></Link>
      <Link href="/dashboard/suppliers"><Truck/>Supplier terms<ArrowRight/></Link>
    </div>
  </section>;
}

export function ReplenishmentWorkspace({ initialId }: { initialId?: string }) {
  const [choice, choose] = useState<SalesProduct | null>();
  const [attempt, retry] = useState(0);
  const lookup = choice === undefined && initialId !== undefined;
  const resolved = useRead(lookup && isId(initialId) ? initialId : null, attempt, catalog.product);
  const product = choice === undefined ? (resolved?.data?.is_active ? resolved.data : null) : choice;
  const waiting = lookup && isId(initialId) && !resolved;
  return <div className="plan-workspace plan-stack">
    <PageHeader title="Replenishment Intelligence" description="Plan orders, review stock coverage and explore supply scenarios."/>
    <div className="plan-selector panel">
      <ProductPicker activeOnly value={product} onChange={item => {
        choose(item);
        if (initialId !== undefined) window.history.replaceState(null, "", "/dashboard/replenishment");
      }}/>
      {product && <span className="plan-product">{product.sku} · {product.base_unit}</span>}
    </div>
    {waiting ? <p role="status">Checking product access…</p> : product ?
      <ProductReport key={product.id} product={product}/> :
      <>{lookup && <Alert tone="warning">{resolved?.data ? "This product is archived." : "This product could not be opened. Choose an active product."}
        {resolved?.error && <Button variant="outline" onClick={() => retry(n => n + 1)}>Retry</Button>}</Alert>}<Start/></>}
  </div>;
}

function ProductReport({ product }: { product: SalesProduct }) {
  const [version, bump] = useState(0);
  const [message, notify] = useState("");
  const load = useRead(product.id, version, planning.exposure);
  function refresh(note = "") {
    notify(note);
    bump(v => v + 1);
  }
  if (!load) return <ChartCard title="Planning evidence" loading/>;
  if (!load.data || load.data.evidence.readiness.product_id !== product.id) return <ErrorState title="Planning evidence unavailable"
    description={load.error ?? "Choose a product again."} action={<Button onClick={() => refresh()}>Retry</Button>}/>;
  return <>
    {message && <Alert tone={message.includes("conflict") ? "warning" : "info"}>{message}</Alert>}
    <Snapshot key={version} initial={load.data} refresh={refresh}/>
  </>;
}

function Snapshot({ initial, refresh }: { initial: Exposure; refresh: (message?: string) => void }) {
  const [report, replace] = useState(initial);
  const [names, rename] = useState<string[]>([]);
  const [selected, select] = useState(0);
  const e = report.evidence;
  const r = e.readiness;
  const planningDate = r.business_date_utc;
  const [changed, setChanged] = useState(false);
  const [expired, expire] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => expire(true), Math.max(0, Date.parse(planningDate) + 86400000 - Date.now()));
    return () => clearTimeout(timer);
  }, [planningDate]);

  function update(data: Exposure, titles: string[]) {
    if (data.comparisons.length) {
      setChanged(data.evidence.readiness.on_hand !== r.on_hand ||
        data.evidence.calculation?.daily_expectation !== e.calculation?.daily_expectation ||
        JSON.stringify(data.evidence.inbound_lines) !== JSON.stringify(e.inbound_lines));
    }
    replace(data);
    rename(data.status === "ready" ? titles : []);
    select(data.comparisons.length ? 1 : 0);
  }
  if (expired) return <Alert tone="warning">The UTC planning day changed. <Button onClick={() => refresh()}>Refresh evidence</Button></Alert>;
  return <>
    <div className="plan-toolbar" id="planning-policy">
      <div><StatusBadge tone={e.blockers.length ? "warning" : "success"}>{e.blockers.length ? "Review required" : "Ready to plan"}</StatusBadge>
        <span>{planningDate} UTC · {e.model_name} v{e.model_version} · {e.policy ? "Revision " + e.policy.revision : "No approval"}</span></div>
      <div><Button variant="ghost" onClick={() => refresh()}><RefreshCw size={15}/>Refresh</Button>
        {!e.blockers.includes("product_archived") && <PolicyEditor evidence={e} refresh={refresh}/>}</div>
    </div>
    {e.blockers.length > 0 && <Readiness evidence={e}/>}
    {changed && <Alert tone="info">Stock, sales estimates or deliveries changed. The latest run replaced the baseline and all comparisons together.</Alert>}
    <Summary report={report}/>
    <div className="plan-main" id="net-coverage">
      {report.status === "ready" ? <CoverageChart report={report} names={names} selected={selected} select={select}/> :
        <section className="panel plan-locked">
          <ListChecks size={32} aria-hidden/><h2>Coverage awaits verified inputs</h2>
          <p>Use the checklist above to unlock the 28-day projection and scenario studio.</p>
        </section>}
      <Decision evidence={e}/>
    </div>
    <Supply evidence={e}/>
    {report.status === "ready" && <>
      <Studio report={report} update={update} refresh={refresh} clear={() => {
        if (report.comparisons.length) update({ ...report, comparisons: [] }, []);
      }}/>
      {!!report.comparisons.length && <><p role="status" className="sr-only">Comparison updated for {names.length} scenarios.</p>
        <Comparison report={report} names={names}/></>}
      <div id="coverage-days"><DailyTable report={report} names={names} selected={selected}/></div>
    </>}
    <div className="sales-note plan-foot">
      <strong>Evidence & assumptions · Forecast origin {r.forecast_readiness.forecast_origin} UTC</strong>
      <p>{report.status === "ready" ? report.assumptions : "Coverage requires known stock and an explicit no-reservations declaration."} Measured reservations, available-to-promise and inventory position are unavailable.</p>
      <p>Refresh after receipts, sales corrections or supplier edits. Comparisons use one snapshot per run. Product search is separate.</p>
    </div>
  </>;
}
