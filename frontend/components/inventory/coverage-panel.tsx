"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import type { Coverage, Exposure } from "@/lib/exposure";
import { errorText } from "./client";
import { planning } from "./planning";
import { useRead } from "./queries";

function Summary({ value, title }: { value: Coverage; title: string }) {
  return <div className="inventory-stock-summary min-w-0">
    <h4 className="text-card-title">{title}</h4>
    <dl className="coverage-stats">
      <div><dt>First deficit</dt><dd>{value.first_negative_date ?? "None"}</dd></div>
      <div><dt>Lowest net</dt><dd>{value.minimum_net_coverage}</dd></div>
      <div><dt>Peak deficit</dt><dd>{value.peak_cumulative_deficit}</dd></div>
      <div><dt>Days below safety stock</dt><dd>{value.days_below_safety_stock}</dd></div>
      <div><dt>Day 28 net</dt><dd>{value.ending_net_coverage}</dd></div>
    </dl>
  </div>;
}

function Daily({ value, title }: { value: Coverage; title: string }) {
  return <details>
    <summary>{title} daily coverage</summary>
    <div className="coverage-scroll" role="region" aria-label={title + " coverage by date"} tabIndex={0}>
      <table>
        <caption className="sr-only">{title} projected net coverage in base units, UTC</caption>
        <thead><tr>{["Date", "Sales estimate", "Confirmed in", "What-if in", "Net coverage"].map(label =>
          <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{value.days.map(day => <tr key={day.business_date}>
          <th scope="row">{day.business_date}</th>
          <td>{day.expected_sales}</td><td>{day.confirmed_inbound}</td><td>{day.hypothetical_inbound}</td>
          <td>{day.net_coverage}{day.negative ? " · Deficit" : day.below_safety_stock ? " · Below buffer" : ""}</td>
        </tr>)}</tbody>
      </table>
    </div>
  </details>;
}

function Calculator({ initial, refresh }: { initial: Exposure; refresh: () => void }) {
  const [result, setResult] = useState(initial);
  const [quantity, setQuantity] = useState("");
  const [delivery, setDelivery] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  const { evidence, baseline } = result;
  const { policy, readiness } = evidence;
  if (!baseline || !policy) return <>
    <p role="status">Coverage unavailable. Review {result.blockers.map(b => b.replaceAll("_", " ")).join(", ")}.</p>
    <Button variant="outline" onClick={refresh}>Refresh baseline</Button>
  </>;
  const today = readiness.business_date_utc;
  const end = baseline.days[27].business_date;
  const deliveries = evidence.inbound_lines.filter(line => line.expected_delivery_date && line.expected_delivery_date <= end);
  const comparison = result.comparisons[0];
  const scenario = comparison?.projection;
  const suggested = evidence.recommended_quantity;
  const edit = () => {
    setError("");
    if (comparison) setResult({ ...result, comparisons: [] });
  };

  return <>
    <p>MA(28) · {today} – {end} UTC · {readiness.base_unit}</p>
    <p>Recorded start <strong>{readiness.on_hand}</strong> · Fixed safety stock <strong>{policy.safety_stock_units}</strong> · Policy revision {policy.revision}</p>
    <p>{result.assumptions}</p>
    <form className="inventory-form" onChange={edit} onSubmit={async event => {
      event.preventDefault();
      const fields = new FormData(event.currentTarget);
      controller.current?.abort();
      const token = new AbortController();
      controller.current = token;
      setBusy(true);
      setError("");
      try {
        const response = await planning.simulate(readiness.product_id, {
          planning_date: today, policy_revision: policy.revision,
          scenarios: [{
            demand_change_percent: Number(fields.get("demand")),
            ...(delivery && { delay_order_id: delivery, delay_days: Number(fields.get("delay")) }),
            ...(quantity && { order_quantity: Number(quantity), base_unit: policy.base_unit,
              supplier_id: policy.supplier_id, order_date: String(fields.get("placement")) }),
          }],
        }, token.signal);
        if (!token.signal.aborted) setResult(response);
      } catch (reason) {
        if (!token.signal.aborted) setError(errorText(reason));
      } finally {
        if (!token.signal.aborted) setBusy(false);
      }
    }}>
      <Input label="Demand change (%)" name="demand" type="number" min={-100} max={100} step={1}
        defaultValue={0} required disabled={busy} description="Adjust expected sales only." />
      <Input label="Hypothetical order" type="number" max={Number.MAX_SAFE_INTEGER} value={quantity}
        min={Math.ceil(policy.minimum_order_quantity / policy.order_multiple) * policy.order_multiple}
        step={policy.order_multiple} onChange={e => setQuantity(e.target.value)} placeholder="No order" disabled={busy}
        description={`Minimum ${policy.minimum_order_quantity}, multiple of ${policy.order_multiple}.`} />
      {!!suggested && <Button variant="outline" className="inventory-span" disabled={busy}
        onClick={() => { edit(); setQuantity(String(suggested)); }}>Try recommendation ({suggested})</Button>}
      {quantity && <Input label="Order date (UTC)" name="placement" type="date" min={today} max={end}
        required defaultValue={today} disabled={busy} description={`${policy.lead_time_days} calendar days to arrival.`} />}
      {deliveries.length > 0 && <Select label="Delivery to delay" value={delivery} disabled={busy}
        onChange={e => setDelivery(e.target.value)}>
        <option value="">No delay</option>
        {deliveries.map(line => <option key={line.order_id} value={line.order_id}>
          {line.expected_delivery_date} · {line.outstanding_quantity} · {line.order_id.slice(0, 8)}
        </option>)}
      </Select>}
      {delivery && <Input label="Delay (days)" name="delay" type="number" min={1} max={28} step={1}
        required defaultValue={1} disabled={busy} />}
      <div className="inventory-form-actions">
        <Button variant="secondary" onClick={refresh}>Reset to baseline</Button>
        <Button type="submit" loading={busy}>Compare scenario</Button>
      </div>
    </form>
    {error && <p role="alert">{error}</p>}
    <div className="coverage-summary">
      <Summary title="Baseline" value={baseline} />
      {scenario && <Summary title="Hypothetical" value={scenario} />}
    </div>
    <div role="status">{comparison && scenario && <>
      <p>Day 28 net change {comparison.ending_change} {policy.base_unit} · Peak deficit change {comparison.deficit_change}</p>
      {scenario.delayed_delivery_date && <p>Adjusted delivery {scenario.delayed_delivery_date}{scenario.delayed_delivery_date > end && " · Outside 28 days"}</p>}
      {scenario.hypothetical_arrival && <p>Hypothetical arrival {scenario.hypothetical_arrival}{scenario.hypothetical_outside_horizon && " · Outside 28 days"}</p>}
    </>}</div>
    <Daily title="Baseline" value={baseline} />
    {scenario && <Daily title="Hypothetical" value={scenario} />}
  </>;
}

export function CoveragePanel({ product }: { product: string }) {
  const [open, setOpen] = useState(false);
  const [version, setVersion] = useState(0);
  const result = useRead(open ? product : null, version, planning.exposure);
  const refresh = () => setVersion(v => v + 1);
  return <details className="coverage-panel" onToggle={event => {
    setOpen(event.currentTarget.open);
    if (!event.currentTarget.open) refresh();
  }}>
    <summary>28-day stock coverage</summary>
    {open && <p><Link className="underline" href={`/dashboard/replenishment?product_id=${product}`}>Open Replenishment Intelligence</Link></p>}
    {open && (!result ? <p role="status">Checking planning inputs…</p> : result.data
      ? <Calculator initial={result.data} refresh={refresh} key={version} />
      : <><p role="alert">{result.error}</p><Button variant="outline" onClick={refresh}>Retry coverage</Button></>)}
  </details>;
}
