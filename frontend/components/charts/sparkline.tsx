"use client";

import { useCallback } from "react";
import type { ChartDescription, LabeledValue } from "./advanced-types";
import { ChartTable } from "./chart-details";
import { EChart } from "./e-chart";
import { chartNumber, finite } from "./format";
import type { ChartTheme } from "./theme";
import type { ChartOption } from "./types";

export function Sparkline({ data, summary, valueLabel }: ChartDescription & { data: readonly LabeledValue[] }) {
  const options = useCallback((theme: ChartTheme): ChartOption => ({
    grid: { left: 3, right: 3, top: 3, bottom: 3 },
    tooltip: { show: false },
    xAxis: { type: "category", show: false, data: data.map(({ label }) => label), boundaryGap: false },
    yAxis: { type: "value", show: false, scale: true },
    series: [{ type: "line", data: data.map(({ value }) => finite(value) ? value : null),
      connectNulls: false, silent: true, symbol: "circle", symbolSize: 4,
      itemStyle: { color: theme.accent }, lineStyle: { color: theme.accent, width: 2 } }],
  }), [data]);
  if (!data.some(({ value }) => finite(value))) return <span className="sr-only">No trend data</span>;
  return (
    <figure className="chart-sparkline">
      <figcaption className="sr-only">{summary}</figcaption>
      <EChart options={options} size="sparkline" />
      <ChartTable caption={summary} columns={["Period", valueLabel]}
        rows={data.map(({ label, value }) => [label, chartNumber(value)])} />
    </figure>
  );
}
