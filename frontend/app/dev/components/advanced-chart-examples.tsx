"use client";

import { useState } from "react";
import type { ForecastPoint, HeatmapCell } from "@/components/charts/advanced-types";
import { ForecastChart } from "@/components/charts/forecast-chart";
import { HeatmapChart } from "@/components/charts/heatmap-chart";
import { HorizontalBarChart } from "@/components/charts/horizontal-bar-chart";
import { ScatterChart } from "@/components/charts/scatter-chart";
import { Sparkline } from "@/components/charts/sparkline";
import { ChartCard, MetricCard } from "@/components/dashboard";
import { Select } from "@/components/ui/input";

const forecast: ForecastPoint[] = [
  { timestamp: Date.UTC(2026, 10, 1), actual: 38 },
  { timestamp: Date.UTC(2026, 10, 2), actual: 42 },
  { timestamp: Date.UTC(2026, 10, 3), actual: null },
  { timestamp: Date.UTC(2026, 10, 4), actual: 53 },
  { timestamp: Date.UTC(2026, 10, 5), actual: 50 },
  { timestamp: Date.UTC(2026, 10, 6), actual: 56, predicted: 56 },
  { timestamp: Date.UTC(2026, 10, 7), predicted: 60, interval: [51, 69] },
  { timestamp: Date.UTC(2026, 10, 8), predicted: 62, interval: [51, 73] },
  { timestamp: Date.UTC(2026, 10, 9), predicted: 66, interval: [53, 79] },
  { timestamp: Date.UTC(2026, 10, 10), predicted: 69, interval: [54, 84] },
];

function toCells(values: readonly (readonly (number | null)[])[]): HeatmapCell[] {
  return values.flatMap((row, index) => row.map((value, column) => ({
    row: ["Morning", "Midday", "Evening"][index],
    column: ["Mon", "Tue", "Wed", "Thu"][column],
    value,
  })));
}

const demand = toCells([[13, 17, 14, 20], [26, 28, 41, 34], [14, 23, null, 22]]);
const risk = toCells([[4, 8, 5, 12], [20, 25, 58, 32], [7, 21, null, 16]]);
const evaluation = [
  { label: "A", actual: 23, predicted: 27 }, { label: "B", actual: 36, predicted: 31 },
  { label: "C", actual: 42, predicted: 44 }, { label: "D", actual: 53, predicted: 56 },
  { label: "E", actual: 64, predicted: 60 }, { label: "F", actual: 79, predicted: 82 },
  { label: "G", actual: 84, predicted: null },
];
const rankings = [
  { label: "Packaging", value: 180 }, { label: "Hardware", value: 144 },
  { label: "Labels and tape", value: 210 }, { label: "Storage bins", value: 124 },
  { label: "Fasteners", value: null },
];
const trend = [
  { label: "Mon", value: 31 }, { label: "Tue", value: 34 }, { label: "Wed", value: null },
  { label: "Thu", value: 40 }, { label: "Fri", value: 46 },
];
const riskRange = [0, 100] as const;

export function AdvancedChartExamples({ showCharts }: { showCharts: boolean }) {
  const [showRisk, setShowRisk] = useState(false);
  return (
    <div className="chart-lab-advanced">
      <ChartCard title="Demand forecast example" empty={!showCharts}>
        <ForecastChart data={forecast} valueLabel="Units" summary="Sample forecast rises to 69 units as the prediction interval widens" />
      </ChartCard>
      <ChartCard title="Demand and risk patterns" empty={!showCharts}
        filters={<Select label="Heatmap measure" value={showRisk ? "risk" : "demand"}
          onChange={(event) => setShowRisk(event.target.value === "risk")}>
          <option value="demand">Demand</option>
          <option value="risk">Stockout risk</option>
        </Select>}>
        <HeatmapChart data={showRisk ? risk : demand} range={showRisk ? riskRange : undefined}
          valueLabel={showRisk ? "Stockout risk (%)" : "Units demanded"}
          summary={showRisk ? "Sample risk peaks at midday Wednesday" : "Sample demand is highest around midday"} />
      </ChartCard>
      <ChartCard title="Actual versus predicted" empty={!showCharts}>
        <ScatterChart data={evaluation} valueLabel="Units"
          summary="Six complete sample pairs surround the equal-values line. One prediction is missing" />
      </ChartCard>
      <ChartCard title="Product ranking example" empty={!showCharts}>
        <HorizontalBarChart data={rankings} valueLabel="Units shipped"
          summary="Labels and tape lead the sample ranking" />
      </ChartCard>
      <MetricCard title="Sample daily shipments" value={showCharts ? 46 : null}
        comparison="Sample week"
        sparkline={<Sparkline data={trend} valueLabel="Units" summary="Sample shipments rose from 31 on Monday to 46 on Friday." />} />
    </div>
  );
}
