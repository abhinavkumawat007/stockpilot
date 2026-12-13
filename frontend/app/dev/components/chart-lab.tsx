"use client";

import { useState } from "react";
import { ChartCard, SectionHeader } from "@/components/dashboard";
import { LineChart, BarChart, DonutChart } from "@/components/charts/charts";
import type { ChartPoint } from "@/components/charts/types";
import { Switch } from "@/components/ui/checkbox";
import { AdvancedChartExamples } from "./advanced-chart-examples";

const receipts = [
  { label: "Mon", value: 31 }, { label: "Tue", value: 52 }, { label: "Wed", value: 44 },
  { label: "Thu", value: 68 }, { label: "Fri", value: 81 }, { label: "Sat", value: 57 },
  { label: "Sun", value: 63 },
] satisfies ChartPoint[];

const locations = [
  { label: "North", value: 128 }, { label: "East", value: 86 },
  { label: "South", value: 112 }, { label: "West", value: 70 },
] satisfies ChartPoint[];

const channels = [
  { label: "Online", value: 56 }, { label: "Retail", value: 29 }, { label: "Wholesale", value: 15 },
] satisfies ChartPoint[];

export function ChartLab() {
  const [showCharts, setShowCharts] = useState(true);

  return (
    <section className="chart-lab" aria-label="Chart Lab">
      <SectionHeader
        title="Chart Lab"
        description="Sample data for component testing."
        actions={<Switch label="Show sample charts" checked={showCharts} onChange={(event) => setShowCharts(event.target.checked)} />}
      />
      <div className="chart-lab-grid">
        <ChartCard title="Daily receipts" empty={!showCharts}>
          <LineChart data={receipts} valueLabel="Units received" summary="Sample receipts peaked on Friday at 81 units." />
        </ChartCard>
        <ChartCard title="Receipts by location" empty={!showCharts}>
          <BarChart data={locations} valueLabel="Units received" summary="North led the sample locations with 128 units." />
        </ChartCard>
        <ChartCard title="Orders by channel" empty={!showCharts}>
          <DonutChart data={channels} valueLabel="Orders" summary="Online accounted for 56 of 100 sample orders." />
        </ChartCard>
      </div>
      <AdvancedChartExamples showCharts={showCharts} />
    </section>
  );
}
