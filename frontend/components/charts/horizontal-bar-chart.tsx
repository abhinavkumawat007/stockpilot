"use client";

import { useCallback, useMemo } from "react";
import { EmptyState } from "@/components/dashboard/states";
import type { ChartDescription, LabeledValue } from "./advanced-types";
import { categoryAxis, valueAxis } from "./axes";
import { ChartTable } from "./chart-details";
import { EChart } from "./e-chart";
import { chartNumber, finite } from "./format";
import type { ChartTheme } from "./theme";
import type { ChartOption } from "./types";

export function HorizontalBarChart({ data, summary, valueLabel, detailLabel }: ChartDescription & {
  data: readonly (LabeledValue & { detail?: string })[];
  detailLabel?: string;
}) {
  const ranked = useMemo(() => [...data].sort((a, b) => {
    if (finite(a.value) && finite(b.value)) return b.value - a.value;
    return Number(finite(b.value)) - Number(finite(a.value));
  }), [data]);
  const options = useCallback((theme: ChartTheme, compact: boolean): ChartOption => ({
    grid: { left: compact ? 82 : 138, right: 20, top: 10, bottom: 32 },
    xAxis: valueAxis(theme),
    yAxis: { ...categoryAxis(theme, ranked.map(({ label }) => label), compact ? 70 : 125), inverse: true },
    tooltip: { trigger: "axis" },
    series: [{
      type: "bar", name: valueLabel, barMaxWidth: 22,
      data: ranked.map(({ value }) => finite(value) ? value : null),
      itemStyle: { borderRadius: 3,
        color: { type: "linear", x: 0, y: 0, x2: 1, y2: 0,
          colorStops: [{ offset: 0, color: theme.accent }, { offset: 1, color: theme.amber }] } },
    }],
  }), [ranked, valueLabel]);
  if (!ranked.some(({ value }) => finite(value))) return <EmptyState />;
  return (
    <figure className="chart-figure">
      <figcaption className="chart-summary">{summary} · {valueLabel}</figcaption>
      <EChart options={options} />
      <ChartTable caption={valueLabel} columns={["Item", valueLabel, ...(detailLabel ? [detailLabel] : [])]}
        rows={ranked.map(({ label, value, detail }) => [label, chartNumber(value), ...(detailLabel ? [detail] : [])])} />
    </figure>
  );
}
