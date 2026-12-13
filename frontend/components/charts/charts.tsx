"use client";
import type { LinearGradientObject } from "echarts/core";

import { useCallback, useMemo } from "react";
import { EmptyState } from "@/components/dashboard/states";
import { EChart } from "./e-chart";
import type { ChartOption, ChartProps } from "./types";
import type { ChartTheme } from "./theme";

const compactNumber = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 6 });

function gradient(theme: ChartTheme): LinearGradientObject {
  return {
    type: "linear", x: 0, y: 0, x2: 1, y2: 0,
    colorStops: [{ offset: 0, color: theme.accent }, { offset: 1, color: theme.amber }],
  };
}

function Plot({ data, summary, valueLabel, kind }: ChartProps & { kind: "line" | "bar" | "donut" }) {
  const points = useMemo(() => data.filter(({ value }) => Number.isFinite(value) && (kind !== "donut" || value > 0)), [data, kind]);
  const options = useCallback((theme: ChartTheme, compact: boolean): ChartOption => {
    if (kind === "donut") {
      return {
        color: [theme.accent, theme.amber, theme.label],
        tooltip: { trigger: "item" },
        series: [{
          type: "pie", name: valueLabel, radius: ["49%", "72%"],
          label: {
            show: true, position: "outside", alignTo: "labelLine", color: theme.text,
            formatter: ({ dataIndex }) => String(dataIndex + 1),
          },
          labelLine: { length: 8, length2: 8, lineStyle: { color: theme.label } },
          itemStyle: { borderColor: theme.surface, borderWidth: 2, borderRadius: 4 },
          data: points.map(({ label, value }) => ({ name: label, value })),
        }],
      };
    }
    const axisLabel = { color: theme.label, hideOverlap: true };
    const values = points.map(({ value }) => value);
    return {
      grid: { left: 46, right: 14, top: 18, bottom: 36 },
      tooltip: { trigger: "axis", axisPointer: { type: "line", lineStyle: { color: theme.label } } },
      xAxis: {
        type: "category", data: points.map(({ label }) => label), boundaryGap: kind === "bar",
        axisLabel: { ...axisLabel, overflow: "truncate", width: compact ? 44 : 70 },
        axisTick: { show: false }, axisLine: { lineStyle: { color: theme.grid } },
      },
      yAxis: {
        type: "value", splitNumber: 4,
        axisLabel: { ...axisLabel, formatter: (value: number) => compactNumber.format(value) },
        splitLine: { lineStyle: { color: theme.grid, type: "dashed" } },
      },
      series: kind === "line" ? [{
        type: "line", name: valueLabel, data: values,
        symbol: "circle", symbolSize: 6, lineStyle: { width: 2, color: gradient(theme) },
        itemStyle: { color: theme.accent },
      }] : [{
        type: "bar", name: valueLabel, data: values, barMaxWidth: 34,
        itemStyle: { color: gradient(theme), borderRadius: 4 },
      }],
    };
  }, [points, kind, valueLabel]);

  if (!points.length) return <EmptyState />;
  return (
    <figure className="chart-figure">
      <figcaption className="chart-summary">{summary}</figcaption>
      <EChart options={options} />
      {kind === "donut" && (
        <ol className="chart-legend" aria-label="Segments in clockwise order from the top">
          {points.map(({ label, value }, index) => (
            <li key={index}><span>{label}</span> <strong>{number.format(value)}</strong></li>
          ))}
        </ol>
      )}
      <details className="chart-data">
        <summary>View data table</summary>
        <table>
          <caption className="sr-only">{summary}</caption>
          <thead><tr><th scope="col">{kind === "donut" ? "Segment" : "Category"}</th><th scope="col">{valueLabel}</th></tr></thead>
          <tbody>{points.map(({ label, value }, index) => (
            <tr key={index}><th scope="row">{label}</th><td>{number.format(value)}</td></tr>
          ))}</tbody>
        </table>
      </details>
    </figure>
  );
}

export function LineChart(props: ChartProps) { return <Plot {...props} kind="line" />; }
export function BarChart(props: ChartProps) { return <Plot {...props} kind="bar" />; }
export function DonutChart(props: ChartProps) { return <Plot {...props} kind="donut" />; }
