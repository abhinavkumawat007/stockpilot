"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowLeft, CalendarDays, Package, Warehouse } from "lucide-react";
import { HorizontalBarChart } from "@/components/charts/horizontal-bar-chart";
import { Overview } from "@/components/dashboard/overview";
import { ThemeSwitch } from "@/components/theme-switch";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { StatusBadge } from "@/components/ui/feedback";
import { Switch } from "@/components/ui/checkbox";
import { DateRangePicker, validateDateRange, type DateRange } from "@/components/ui/interactive/date-range-picker";
import type { MetricReading, OverviewMetric, OverviewMetrics } from "@/lib/dashboard-metrics";
import { DemandLabPanel } from "./demand-lab-panel";
import { sampleSalesPeriod } from "./sample-demand";
import "./dashboard-lab.css";

const monthEnds = ["2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"] as const;
function sampleMetric(values: readonly [number, number | null, number, number, number], october: boolean): OverviewMetric {
  const index = october ? 3 : 4;
  const readings: MetricReading[] = monthEnds.map((asOf, point) => ({ asOf, value: values[point] }));
  return { status: "ready", current: readings[index], previous: readings[index - 1], history: readings.slice(0, index + 1) };
}
const risks = [
  { label: "Tools", value: 4 }, { label: "Lighting", value: 7 },
  { label: "Safety", value: 3 }, { label: "Parts", value: 5 }, { label: "Storage", value: 2 },
];
const suggestions = [
  ["LED workshop strip", "Lighting", 96],
  ["Insulated gloves", "Safety", 54],
  ["Socket set", "Tools", 32],
] as const;
const movements = [
  ["Cable clips", "Received", "+120", "16:35"],
  ["Utility knife", "Shipped", "−18", "14:10"],
  ["Storage bin", "Adjusted", "+4", "11:26"],
] as const;

function SalesDates({ range, apply }: { range: DateRange; apply: (dates: DateRange) => void }) {
  const [draft, setDraft] = useState(range);
  return (
    <Dialog onOpenChange={(open) => { if (open) setDraft(range); }}>
      <DialogTrigger asChild>
        <Button variant="secondary"><CalendarDays size={16} aria-hidden /> Sales dates</Button>
      </DialogTrigger>
      <DialogContent className="lab-sales-dates" title="Sample sales dates"
        description="Sample sales cover November 2026. The forecast horizon stays fixed.">
        <DateRangePicker today={sampleSalesPeriod.end} value={draft} onChange={setDraft} />
        <DialogClose asChild>
          <Button disabled={!draft.start || !!validateDateRange(draft)} onClick={() => apply(draft)}>Apply dates</Button>
        </DialogClose>
      </DialogContent>
    </Dialog>
  );
}

export function DashboardLab() {
  const [range, setRange] = useState(sampleSalesPeriod);
  const [october, setOctober] = useState(false);
  const values: OverviewMetrics = {
    products: sampleMetric([216, 225, 231, 240, 248], october),
    stock: sampleMetric([104500, null, 112310, 109230, 118460], october),
    low: sampleMetric([28, 23, 25, 19, 26], october),
    orders: sampleMetric([10, 13, 7, 0, 14], october),
  };
  const levels = october ? { healthy: 216, low: 19, out: 5 } : { healthy: 216, low: 26, out: 6 };

  return (
    <main className="dashboard-lab">
      <header>
        <Link href="/dev/components"><ArrowLeft size={15} aria-hidden /> Components</Link>
        <div className="lab-snapshot"><Switch label="October KPI snapshot" checked={october}
          onChange={(event) => setOctober(event.target.checked)} /></div>
        <ThemeSwitch />
      </header>
      <Overview
        context={<>
          <span><Warehouse size={16} aria-hidden /> Sample workspace · KPI snapshot {october ? "Oct 31" : "Nov 30"}, 2026</span>
          <StatusBadge tone="warning">Illustrative data only</StatusBadge>
        </>}
        dateControl={<SalesDates range={range} apply={setRange} />}
        levels={levels}
        values={values}
        demandPanel={<DemandLabPanel period={range} />}
        risk={<HorizontalBarChart data={risks} valueLabel="Products at risk" summary="Sample categories" />}
        replenishment={
          <ul className="lab-suggestions" aria-label="Illustrative reorder quantities">
            {suggestions.map(([product, category, quantity]) => (
              <li key={product}>
                <Package aria-hidden size={18} />
                <div>{product}<small>{category}</small></div>
                <strong>{quantity} units</strong>
              </li>
            ))}
          </ul>
        }
        activity={
          <ul className="lab-movements" aria-label="Sample inventory movements on November 30 in UTC">
            {movements.map(([product, type, quantity, time]) => (
              <li key={product}>
                <span>{product}</span>
                <StatusBadge tone={type === "Received" ? "success" : type === "Shipped" ? "info" : "neutral"}>{type}</StatusBadge>
                <strong>{quantity} <span className="sr-only">units</span></strong>
                <time>{time}</time>
              </li>
            ))}
          </ul>
        }
      />
    </main>
  );
}
