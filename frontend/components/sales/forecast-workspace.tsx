"use client";

import Link from "next/link";
import { useState } from "react";
import { CalendarCheck, ChartNoAxesCombined, History, RefreshCw, TrendingUp } from "lucide-react";
import { ChartCard, MetricCard, PageHeader, SectionHeader } from "@/components/dashboard";
import { ForecastChart } from "@/components/charts/forecast-chart";
import { chartDate } from "@/components/charts/format";
import { useRead } from "@/components/inventory/queries";
import { StatusBadge, Alert, Progress } from "@/components/ui/feedback";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollRegion } from "@/components/ui/scroll-region";
import { completedDate, isBusinessDate, reasons, sourceLabels, type Forecast } from "@/lib/sales";
import { ProductPicker, type SalesProduct } from "./product-picker";
import { sales } from "./client";

const day = 86_400_000;
const integer = new Intl.NumberFormat("en-US");
const startOfWindow = (end: string) => new Date(Date.parse(end) - 27 * day).toISOString().slice(0, 10);

async function loadWindow(key: string, signal: AbortSignal) {
  const params = new URLSearchParams(key);
  const id = params.get("product") ?? "";
  const origin = params.get("origin") ?? "";
  const unit = params.get("unit");
  const result = await sales.snapshot(id, origin, signal);
  const changed = new Error("Sales or product details changed. Refresh the forecast to check the latest records.");
  if (result.product_id !== id || result.forecast_origin !== origin) throw changed;
  const model = result.forecast;
  if (!model) return { result, points: [] };
  if (model.predictions.some(p => p.base_unit !== unit)) throw changed;
  const actual = result.history.map(row => ({ timestamp: Date.parse(row.business_date), actual: row.units_sold }));
  const future = model.predictions.map(p => ({ timestamp: Date.parse(p.target_date), predicted: p.predicted_units }));
  return { result, points: [...actual, ...future] };
}

function Coverage({ result }: { result: Forecast }) {
  return <section className="sales-surface forecast-coverage" aria-label="Sales coverage">
    <div className="forecast-line"><SectionHeader title="More sales history needed"
      description="MA(28) needs 28 consecutive days of complete, verified customer sales. Missing dates stay unknown." />
      <StatusBadge tone="warning">Insufficient data</StatusBadge></div>
    <strong>{result.verified_days} of {result.required_history_days} days eligible</strong>
    <Progress max={result.required_history_days} value={result.verified_days} label="Eligible days" />
    <dl className="sales-counts">{[
      ["Missing", result.missing_days], ["Incomplete", result.incomplete_days], ["Unverified", result.unverified_days],
      ["Unit mismatch", result.unit_mismatch_days], ["Invalid", result.invalid_days],
    ].map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
    <ul className="sales-note">{result.reason_codes.map(code => <li key={code}>{reasons[code] ?? "Review the sales observations."}</li>)}</ul>
    <Link className="forecast-link" href="/dashboard/sales">Record sales or import CSV in Sales History →</Link>
  </section>;
}

function Report({ data, product }: { data: Awaited<ReturnType<typeof loadWindow>>; product: SalesProduct }) {
  const { result, points } = data;
  const model = result.forecast;
  const unit = product.base_unit;
  const first = chartDate(Date.parse(startOfWindow(result.forecast_origin)));
  const last = chartDate(Date.parse(result.forecast_origin));
  if (!model) return <>
    <p className="sales-note" role="status">{product.name} · {product.sku} · {unit} · {first} – {last} UTC</p>
    <Coverage result={result} />
  </>;
  const predictions = model.predictions;
  const start = Date.parse(predictions[0].target_date);
  const range = chartDate(start) + " – " + chartDate(Date.parse(predictions[27].target_date));
  const daily = String(model.average_daily_units);
  const display = daily.length > 10 ? "≈ " + model.average_daily_units.toPrecision(6) : daily;
  return <>
    <div className="forecast-line" role="status">
      <SectionHeader title={product.name} description={product.sku + " · " + unit + " · Forecast for " + range + " UTC"} />
      <StatusBadge tone="success">MA(28) · v{model.model_version}</StatusBadge>
    </div>
    <div className="forecast-metrics">
      <MetricCard title="Expected sales" value={integer.format(BigInt(model.total_predicted_units))} icon={<TrendingUp />} comparison={unit + " · Next 28 days"} />
      <MetricCard title="Daily average" value={display} valueLabel={daily} icon={<ChartNoAxesCombined />} comparison={unit + " per day"} />
      <MetricCard title="Recorded sales" value={integer.format(BigInt(model.historical_units_sold))} icon={<History />} comparison={unit + " · Prior 28 days"} />
      <MetricCard title="Eligible days" value={result.verified_days + " / 28"} icon={<CalendarCheck />} comparison="Complete coverage" />
    </div>
    <ChartCard title="Sales outlook" description={"History through " + last + " UTC · " + model.model_name + " v" + model.model_version}>
      <ForecastChart data={points} summary="Each forecast day repeats the previous 28 days’ average." valueLabel={"Units sold (" + unit + ")"}
        reporting={{ historyLabel: "Recorded sales", forecastLabel: "Expected sales", forecastStart: start, unitAxis: true }} />
      <p className="sales-note">{model.limitation} Actual sales may differ.</p>
    </ChartCard>
    <div className="forecast-detail">
      <section className="sales-surface">
        <SectionHeader title="Daily predictions" description={range + " UTC"} />
        <p className="sales-note forecast-scroll-hint">Scroll the table for all dates and units.</p>
        <ScrollRegion className="forecast-scroll" label="Daily predictions">
          <table aria-label="Daily predictions">
            <thead><tr>{["Step", "Target date", "Predicted units", "Unit"].map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
            <tbody>{predictions.map(p => <tr key={p.horizon_step}><th scope="row">{p.horizon_step}</th>
              <td>{p.target_date}</td><td>{String(p.predicted_units)}</td><td>{p.base_unit}</td></tr>)}</tbody>
          </table>
        </ScrollRegion>
      </section>
      <section className="sales-surface">
        <SectionHeader title="Forecast details" description={model.model_name + " · Version " + model.model_version} />
        <p className="sales-note">Sales window · {first} – {last} UTC</p>
        <dl className="sales-counts">
          <div><dt>User-attested</dt><dd>{result.user_attested_days} days</dd></div>
          <div><dt>Recorded verification</dt><dd>{result.recorded_verification_days} days</dd></div>
        </dl>
        {Object.entries(sourceLabels).map(([key, label]) => {
          const count = result.source_day_counts[key as keyof typeof sourceLabels];
          return count ? <p className="sales-note" key={key}>{label} · {count} days</p> : null;
        })}
        <p className="sales-note">Generated {result.generated_at.slice(0, 16).replace("T", " ")} UTC. Historical origins use current corrections.</p>
        <Link className="forecast-link" href="/dashboard/sales">Review Sales History →</Link>
        <Link className="forecast-link" href={`/dashboard/replenishment?product_id=${product.id}`}>Check current replenishment readiness →</Link>
      </section>
    </div>
  </>;
}

function WindowReport({ product, origin }: { product: SalesProduct; origin: string }) {
  const [version, refresh] = useState(0);
  const response = useRead(new URLSearchParams({ product: product.id, origin, unit: product.base_unit }).toString(), version, loadWindow);
  if (!response) return <ChartCard loading title="Sales forecast" />;
  if (!response.data) return <Alert tone="danger">{response.error} <Button variant="secondary" onClick={() => refresh(v => v + 1)}>Retry</Button></Alert>;
  return <Report data={response.data} product={product} />;
}

export function ForecastWorkspace() {
  const [product, select] = useState<SalesProduct | null>(null);
  const [origin, setOrigin] = useState(completedDate);
  const [version, refresh] = useState(0);
  const max = completedDate();
  const valid = isBusinessDate(origin) && origin >= "0001-01-28" && origin <= max;
  return <div className="inventory-workspace forecast-workspace">
    <PageHeader title="Demand Forecasting" description="Explore expected customer sales over the next 28 days using a moving average."
      actions={<Button variant="secondary" disabled={!product || !valid} onClick={() => refresh(v => v + 1)}><RefreshCw size={16} aria-hidden />Refresh</Button>} />
    <section aria-label="Forecast controls" className="sales-surface forecast-controls">
      <ProductPicker value={product} onChange={select} activeOnly />
      <Input type="date" label="Forecast origin (UTC)" min="0001-01-28" max={max} value={origin}
        onChange={e => setOrigin(e.target.value)} error={!valid ? "Choose a completed UTC date." : undefined} />
    </section>
    {!product ? <ChartCard title="Sales outlook" empty emptyState={<div className="forecast-intro">
      <ChartNoAxesCombined size={36} aria-hidden /><SectionHeader title="Choose an active product"
        description="Search by name or SKU to check sales coverage and view a 28-day forecast." />
      <Link className="forecast-link" href="/dashboard/inventory">Manage inventory →</Link>
    </div>} /> : valid && <WindowReport key={[product.id, origin, version].join("/")} product={product} origin={origin} />}
  </div>;
}
