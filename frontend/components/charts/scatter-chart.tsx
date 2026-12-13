"use client";

import { useCallback, useMemo } from "react";
import { EmptyState } from "@/components/dashboard/states";
import type { ChartDescription, EvaluationPoint } from "./advanced-types";
import { valueAxis } from "./axes";
import { ChartLegend, ChartTable } from "./chart-details";
import { EChart } from "./e-chart";
import { chartNumber, chartTooltip, finite } from "./format";
import type { ChartTheme } from "./theme";
import type { ChartOption } from "./types";

export function ScatterChart({ data, summary, valueLabel }: ChartDescription & { data: readonly EvaluationPoint[] }) {
  const pairs = useMemo(() => data.flatMap(({ label, actual, predicted }) =>
    finite(actual) && finite(predicted) ? [{ label, actual, predicted }] : []), [data]);
  const options = useCallback((theme: ChartTheme): ChartOption => {
    const low = pairs.reduce((min, { actual, predicted }) => Math.min(min, actual, predicted), Infinity);
    const high = pairs.reduce((max, { actual, predicted }) => Math.max(max, actual, predicted), -Infinity);
    const space = (high - low) * 0.08 || Math.max(1, Math.abs(low) * 0.08);
    const axis = { ...valueAxis(theme), min: low - space, max: high + space,
      nameLocation: "middle" as const, nameTextStyle: { color: theme.label } };
    return {
      grid: { left: 62, right: 16, top: 14, bottom: 50 },
      xAxis: { ...axis, name: "Actual", nameGap: 30 },
      yAxis: { ...axis, name: "Predicted", nameGap: 44 },
      tooltip: { trigger: "item",
        formatter: (params) => {
          const item = Array.isArray(params) ? params[0] : params;
          const row = item && pairs[item.dataIndex];
          if (!row) return "";
          return chartTooltip(row.label, [
            ["Actual", chartNumber(row.actual)], ["Predicted", chartNumber(row.predicted)],
          ]);
        } },
      series: [
        { type: "line", data: [[low - space, low - space], [high + space, high + space]], symbol: "none",
          lineStyle: { type: "dashed", color: theme.amber }, silent: true, tooltip: { show: false } },
        { type: "scatter", data: pairs.map(({ actual, predicted }) => [actual, predicted]),
          symbolSize: 8, itemStyle: { color: theme.accent, borderColor: theme.surface, borderWidth: 1 } },
      ],
    };
  }, [pairs]);
  if (!pairs.length) return <EmptyState />;
  return (
    <figure className="chart-figure">
      <figcaption className="chart-summary">{summary} · {valueLabel}</figcaption>
      <ChartLegend items={[{ label: "Observation", mark: "point" }, { label: "Equal values", mark: "dashed" }]} />
      <EChart options={options} />
      <ChartTable caption={valueLabel} columns={["Observation", "Actual", "Predicted"]}
        rows={data.map(({ label, actual, predicted }) => [label, chartNumber(actual), chartNumber(predicted)])} />
    </figure>
  );
}
