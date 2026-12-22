import Link from "next/link";
import { ArrowUpRight, CalendarClock, PackageCheck, PackageOpen, Truck } from "lucide-react";
import { ChartCard, MetricCard } from "@/components/dashboard";
import { StatusBadge } from "@/components/ui/feedback";
import type { Recommendation } from "@/lib/replenishment";
import type { Exposure } from "@/lib/exposure";

const reasons: Record<string, [string, string]> = {
  unknown_stock: ["Record an opening count.", "inventory"],
  insufficient_sales_history: ["Complete the last 28 days of verified sales.", "sales"],
  supplier_missing: ["Link an active supplier to this product.", "suppliers"],
  supplier_inactive: ["The supplier is inactive. Review available sources.", "suppliers"],
  supplier_unlinked: ["The approved supplier link was removed.", "suppliers"],
  supplier_limit: ["Too many supplier links to assess safely.", "suppliers"],
  lead_time_invalid: ["Correct invalid supplier lead times.", "suppliers"],
  lead_time_missing: ["Set the missing lead time.", "suppliers"],
  order_constraints_missing: ["Confirm ordering constraints.", "suppliers"],
  delivery_date_missing: ["Resolve undated deliveries.", "purchase-orders"],
  delivery_overdue: ["Review overdue deliveries.", "purchase-orders"],
  unavailable_supply_data: ["Check order quantities and receipt counters.", "purchase-orders"],
  unsupported_unit: ["Reconcile product base units.", "inventory"],
  product_archived: ["This product is archived.", "inventory"],
  policy_incomplete: ["Choose and approve a planning policy.", ""],
  terms_changed: ["Supplier terms changed. Review and approve again.", ""],
  supplier_choice_required: ["Choose one of the linked suppliers.", ""],
  business_calendar_unavailable: ["Business days are unsupported. Review the calendar basis.", ""],
  reservations_untracked: ["Reservations are untracked. Strict mode blocks planning.", ""],
  forecast_horizon_insufficient: ["Lead time and review must fit the 28 available dates.", ""],
  forecast_unavailable: ["Current MA(28) projections are unavailable.", "forecasts"],
  delivery_timing_gap: ["Later supply leaves earlier sales uncovered. Review delivery dates.", "purchase-orders"],
  order_quantity_limit: ["The order exceeds the supported quantity limit.", ""],
};
const links: Record<string, string> = { inventory: "Inventory", sales: "Sales History", suppliers: "Suppliers", "purchase-orders": "Purchasing", forecasts: "Forecasts" };
export const supplierName = (e: Recommendation, id: string) =>
  e.readiness.suppliers.find(s => s.supplier_id === id)?.supplier_name ?? "Supplier " + id.slice(0, 8);

export function Readiness({ evidence: e }: { evidence: Recommendation }) {
  const f = e.readiness.forecast_readiness;
  const actionable = e.blockers.filter(code => code !== "reservations_untracked" || e.policy);
  return <ChartCard title="Planning checklist" description={`${f.verified_days} of 28 sales days verified through ${f.forecast_origin} UTC`}
    actions={<StatusBadge tone="warning">{e.status === "blocked" ? "Setup required" : "Unavailable"}</StatusBadge>}>
    <ul className="plan-checklist">{actionable.map(code => {
      const [message, route] = reasons[code] ?? [code.replaceAll("_", " "), ""];
      return <li key={code}><span>{message}</span>{route ?
        <Link className="plan-link" href={"/dashboard/" + route}>{links[route]} <ArrowUpRight size={14} /></Link> :
        <a href="#planning-policy" className="plan-link">Planning policy ↑</a>}</li>;
    })}</ul>
  </ChartCard>;
}

export function Summary({ report }: { report: Exposure }) {
  const { readiness: r, calculation: c, recommended_quantity: qty } = report.evidence;
  return <div className="plan-metrics">
    <MetricCard title="On hand" icon={<PackageOpen size={17}/>} value={r.on_hand} missingLabel="Count unknown" comparison={r.base_unit + " · Recorded"} />
    <MetricCard title="Daily sales" icon={<CalendarClock size={17}/>} value={c?.daily_expectation} missingLabel="Awaiting evidence" comparison={r.base_unit + " · MA(28)"} />
    <MetricCard title="Incoming" icon={<Truck size={17}/>} value={r.inbound.confirmed_units} missingLabel="Needs review" comparison={r.base_unit + " · All open dates"} />
    <MetricCard title="Suggested order" icon={<PackageCheck size={17}/>} value={qty} missingLabel="Withheld" comparison={qty === 0 ? "No order needed" : r.base_unit + " · Review today"} />
  </div>;
}

export function Decision({ evidence: e }: { evidence: Recommendation }) {
  const { policy: p, calculation: c, readiness: r, recommended_quantity: qty } = e;
  return <ChartCard title="Order recommendation" className="plan-decision">
    {qty === null ? <p>No quantity available. Resolve the planning checklist first.</p> :
      <><strong className="plan-quantity">{qty === 0 ? "No order needed" : qty + " " + r.base_unit}</strong>
        <p className="sales-note">{qty === 0 ? "Recorded stock and eligible receipts cover the periodic target." :
          `Gap ${c?.raw_gap} · +${c?.minimum_extra_units} for MOQ · +${c?.multiple_extra_units} for the order multiple.`}</p></>}
    {c && p && <>
      <dl className="plan-facts">
        <div><dt>Protection period</dt><dd>{e.protection_days} days</dd></div>
        <div><dt>Reorder point</dt><dd>{c.reorder_point}</dd></div>
        <div><dt>Order-up-to target</dt><dd>{c.order_up_to_target}</dd></div>
        <div><dt>Eligible inbound</dt><dd>{c.eligible_inbound}</dd></div>
      </dl>
      {c.timing_warnings.map(w => <p key={w} className="plan-warning">{w === "shortfall_before_arrival" ?
        "Sales may exceed supply before arrival." : "A deficit remains possible from the arrival day."}</p>)}
      <details><summary>Calculation breakdown</summary>
        <p>{supplierName(e, p.supplier_id)} · Revision {p.revision} · {r.base_unit}</p>
        <dl className="plan-facts">
          <div><dt>Daily expectation</dt><dd>{c.daily_expectation}</dd></div>
          <div><dt>Lead time · {p.lead_time_days} days</dt><dd>{c.lead_time_demand}</dd></div>
          <div><dt>Review · {p.review_days} days</dt><dd>{c.review_period_demand}</dd></div>
          <div><dt>Fixed safety stock</dt><dd>{p.safety_stock_units}</dd></div>
          <div><dt>Physical stock</dt><dd>{r.on_hand}</dd></div>
          <div><dt>Raw gap</dt><dd>{c.raw_gap}</dd></div>
          <div><dt>Minimum / multiple</dt><dd>{p.minimum_order_quantity} / {p.order_multiple}</dd></div>
        </dl>
        <p className="sales-note">{c.explanation} The reorder point covers lead time. Today’s target also covers the review period.</p>
      </details>
    </>}
    <Link href="/dashboard/purchase-orders" className="plan-link">View purchasing <ArrowUpRight size={14}/></Link>
  </ChartCard>;
}

export function Supply({ evidence: e }: { evidence: Recommendation }) {
  const { readiness: r, policy: p } = e;
  return <div className="plan-pair">
    <ChartCard title="Supplier & policy" actions={<StatusBadge tone={r.policy_status === "approved" ? "success" : "warning"}>{r.policy_status}</StatusBadge>}>
      {p ? <>
        <strong>{supplierName(e, p.supplier_id)}</strong>
        <dl className="plan-facts">
          <div><dt>Approved lead time</dt><dd>{p.lead_time_days} {p.lead_time_basis.replace("_", " ")}</dd></div>
          <div><dt>Review interval</dt><dd>{p.review_days} days</dd></div>
          <div><dt>Fixed safety stock</dt><dd>{p.safety_stock_units} {p.base_unit}</dd></div>
          <div><dt>Minimum / multiple</dt><dd>{p.minimum_order_quantity} / {p.order_multiple}</dd></div>
        </dl>
        <p className="sales-note">Revision {p.revision} · Approved {p.approved_at.slice(0, 10)} · {p.reservation_mode === "strict" ? "Strict reservations" : "Owner attests no reservations"}</p>
        <details><summary>Approval evidence</summary><p>Owner {p.approved_by}</p><p>Approved {p.approved_at}</p><p>Terms reviewed {p.terms_updated_at}</p></details>
      </> : <p>No policy approved. Select a linked supplier and explicitly approve the planning inputs.</p>}
      <Link className="plan-link" href="/dashboard/suppliers">Manage suppliers <ArrowUpRight size={14}/></Link>
    </ChartCard>
    <ChartCard title="Confirmed deliveries" description="Outstanding quantities across all suppliers" actions={<Link href="/dashboard/purchase-orders" className="plan-link">Purchasing ↗</Link>}>
      {r.inbound.issues.length ? <p className="plan-warning">Reconcile {r.inbound.issues.map(i => i.replaceAll("_", " ")).join(", ")} before using incoming quantities.</p> :
        e.inbound_lines.length ? <ul className="plan-arrivals">{e.inbound_lines.map(l => <li key={l.order_id}>
          <div><strong>{supplierName(e, l.supplier_id)}</strong><p className="sales-note">PO {l.order_id.slice(0, 8)} · {l.status.replace("_", " ")}</p></div>
          <div><strong>{l.outstanding_quantity} {l.base_unit}</strong><p className={l.delivery_status === "scheduled" ? "sales-note" : "plan-warning"}>
            {l.delivery_status === "overdue" && "Overdue · "}{l.expected_delivery_date ?? "Date unknown"}</p></div>
        </li>)}</ul> : <p>No outstanding confirmed deliveries for this product.</p>}
    </ChartCard>
  </div>;
}
