import { useEffect, useRef, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { ChartCard } from "@/components/dashboard";
import { Button, IconButton } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Alert } from "@/components/ui/feedback";
import { InventoryApiError, errorText } from "@/components/inventory/client";
import { planning } from "@/components/inventory/planning";
import type { Exposure, Scenario } from "@/lib/exposure";
import { supplierName } from "./evidence";

export type Ready = Extract<Exposure, { status: "ready" }>;
export type Series = { style: number; label: string; value: Ready["baseline"] };
type Draft = { id: number; name: string; demand: string; delivery: string; delay: string; quantity: string; date: string };
function blank(id: number, date: string): Draft {
  return { id, date, name: "", demand: "0", delivery: "", delay: "1", quantity: "" };
}
const letter = (i: number) => String.fromCharCode(65 + i);
const caption = (i: number, draft: Draft) => letter(i) + (draft.name.trim() ? " · " + draft.name.trim() : "");

export function Studio({ report, clear, update, refresh }: {
  report: Ready; clear: () => void; update: (data: Exposure, titles: string[]) => void; refresh: (message: string) => void;
}) {
  const { policy: p, readiness: r, recommended_quantity: suggested, inbound_lines } = report.evidence;
  const start = r.business_date_utc;
  const end = report.baseline.days[27].business_date;
  const [drafts, set] = useState([blank(0, start)]);
  const [busy, wait] = useState(false);
  const [error, warn] = useState("");
  const next = useRef(1);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  if (!p) return null;
  const deliveries = inbound_lines.filter(l => l.expected_delivery_date && l.expected_delivery_date <= end);
  const change = (values: Draft[]) => { clear(); warn(""); set(values); };
  const modify = (id: number, patch: Partial<Draft>) => change(drafts.map(d => id === d.id ? { ...d, ...patch } : d));

  return <ChartCard className="plan-studio" title="Scenario studio"
    description="Test up to three alternatives against one fresh baseline. Nothing is ordered or saved."
    actions={<Button variant="outline" disabled={busy || drafts.length >= 3} onClick={() => change([...drafts, blank(next.current++, start)])}>
      <Plus size={15}/> Add scenario</Button>}>
    <form className="plan-stack" onSubmit={async event => {
      event.preventDefault();
      if (busy) return;
      const scenarios: Scenario[] = drafts.map(d => ({
        demand_change_percent: Number(d.demand),
        ...(d.delivery && { delay_order_id: d.delivery, delay_days: Number(d.delay) }),
        ...(d.quantity && { order_quantity: Number(d.quantity), order_date: d.date, supplier_id: p.supplier_id, base_unit: p.base_unit }),
      }));
      const payload = { scenarios, policy_revision: p.revision, planning_date: start };
      if (new TextEncoder().encode(JSON.stringify(payload)).length > 8192) return warn("Reduce the request to 8 KiB.");
      const token = new AbortController();
      clear();
      active.current = token;
      wait(true);
      warn("");
      try {
        const response = await planning.simulate(r.product_id, payload, token.signal);
        if (!token.signal.aborted) {
          if (response.evidence.readiness.product_id !== r.product_id || response.evidence.readiness.business_date_utc !== start
            || response.evidence.policy?.revision !== p.revision || response.evidence.policy.terms_updated_at !== p.terms_updated_at) {
            refresh("The planning snapshot changed. Check the refreshed evidence and try again.");
          } else update(response, drafts.map((draft, i) => caption(i, draft)));
        }
      } catch (reason) {
        if (token.signal.aborted) return;
        if (reason instanceof InventoryApiError && reason.status === 409) refresh("Policy or date changed. Review the refreshed baseline.");
        else warn(errorText(reason));
      } finally {
        if (!token.signal.aborted) wait(false);
      }
    }}>
      <p className="sales-note">{supplierName(report.evidence, p.supplier_id)} · {p.lead_time_days} calendar days · Minimum {p.minimum_order_quantity} {p.base_unit} · Multiple {p.order_multiple}</p>
      {drafts.map((d, index) => <fieldset key={d.id} className="plan-case" disabled={busy}>
        <legend className="sr-only">Scenario {letter(index)}</legend>
        <div className="plan-case-head"><strong>Scenario {letter(index)}</strong>
          <Input aria-label={`Name ${letter(index)}`} label="Local name" maxLength={24} value={d.name} placeholder="Optional name" onChange={e => modify(d.id, { name: e.target.value })}/>
          <IconButton label={`Remove scenario ${letter(index)}`} disabled={drafts.length === 1} onClick={() => change(drafts.filter(v => v.id !== d.id))}><Trash2 size={16}/></IconButton>
        </div>
        <div className="plan-case-grid">
          <Input label="Demand change (%)" type="number" min={-100} max={100} step={1} required value={d.demand} onChange={e => modify(d.id, { demand: e.target.value })}/>
          <Select label="Delivery to delay" disabled={!deliveries.length} value={d.delivery} onChange={e => modify(d.id, { delivery: e.target.value })}>
            <option value="">{deliveries.length ? "No delay" : "None scheduled"}</option>
            {deliveries.map(l => <option key={l.order_id} value={l.order_id}>{l.expected_delivery_date} · {l.outstanding_quantity} · {l.order_id.slice(0, 8)}</option>)}
          </Select>
          <Input label="Delay (days)" disabled={!d.delivery} type="number" required min={1} max={28} value={d.delivery ? d.delay : ""} onChange={e => modify(d.id, { delay: e.target.value })}/>
          <Input label="What-if quantity" type="number" placeholder="No order" value={d.quantity} max={Number.MAX_SAFE_INTEGER}
            min={Math.ceil(p.minimum_order_quantity / p.order_multiple) * p.order_multiple} step={p.order_multiple}
            onChange={e => modify(d.id, { quantity: e.target.value })}/>
          <Input label="Order date (UTC)" type="date" min={start} max={end} required disabled={!d.quantity} value={d.date} onChange={e => modify(d.id, { date: e.target.value })}/>
        </div>
        {!!suggested && <Button variant="ghost" onClick={() => modify(d.id, { quantity: String(suggested), date: start })}>Copy suggestion · {suggested} {p.base_unit}</Button>}
      </fieldset>)}
      {error && <Alert tone="danger">{error}</Alert>}
      <div className="inventory-form-actions">
        <Button variant="secondary" onClick={() => refresh("Scenarios cleared. Baseline refreshed.")}>Reset to baseline</Button>
        <Button type="submit" loading={busy}>Compare scenarios</Button>
      </div>
    </form>
  </ChartCard>;
}

export function Comparison({ report, names }: { report: Ready; names: string[] }) {
  return <ChartCard title="Scenario comparison" description="Changes in parentheses are relative to this run’s baseline. All quantities use the product base unit."
    actions={<a className="plan-link" href="#net-coverage">View chart ↑</a>}>
    <div role="region" aria-label="Comparison results" tabIndex={0} className="plan-scroll">
      <table><thead><tr>{["Case", "Day 28 net", "Minimum", "First deficit", "Below buffer", "Peak deficit", "Delivery changes"].map(x => <th key={x} scope="col">{x}</th>)}</tr></thead>
        <tbody>{[report.baseline, ...report.comparisons.map(c => c.projection)].map((v, i) => {
          const c = report.comparisons[i - 1];
          const original = report.evidence.inbound_lines.find(l => l.order_id === c?.inputs.delay_order_id);
          const delta = (n: string | number) => c && <small> ({n})</small>;
          return <tr key={i}><th scope="row">{i ? names[i - 1] : "Baseline"}</th>
            <td>{v.ending_net_coverage}{delta(c?.ending_change)}</td><td>{v.minimum_net_coverage}{delta(c?.minimum_change)}</td>
            <td>{v.first_negative_date ?? "None"}</td><td>{v.days_below_safety_stock} days{delta(c?.below_threshold_days_change)}</td>
            <td>{v.peak_cumulative_deficit}{delta(c?.deficit_change)}</td>
            <td>{original && v.delayed_delivery_date && <div>{original.expected_delivery_date} → {v.delayed_delivery_date}{v.delayed_delivery_date > v.days[27].business_date && " · Outside horizon"}</div>}
              {v.hypothetical_arrival && <div>What-if {v.hypothetical_arrival}{v.hypothetical_outside_horizon && " · Outside horizon"}</div>}
              {!original && !v.hypothetical_arrival && "Unchanged"}</td></tr>;
        })}</tbody></table>
    </div>
  </ChartCard>;
}
