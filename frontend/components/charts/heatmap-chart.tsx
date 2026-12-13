"use client";

import { useCallback, useMemo } from "react";
import { EmptyState } from "@/components/dashboard/states";
import type { ChartDescription, HeatmapCell } from "./advanced-types";
import { categoryAxis } from "./axes";
import { ChartTable } from "./chart-details";
import { EChart } from "./e-chart";
import { chartNumber, chartTooltip, finite } from "./format";
import type { ChartTheme } from "./theme";
import type { ChartOption } from "./types";

export function HeatmapChart({ data, summary, valueLabel, range }: ChartDescription & {
  data: readonly HeatmapCell[];
  range?: readonly [min: number, max: number];
}) {
  const grid = useMemo(() => {
    const columns = [...new Set(data.map((cell) => cell.column))];
    const rows = [...new Set(data.map((cell) => cell.row))];
    const cells = new Map(data.map((cell) => [JSON.stringify([cell.row, cell.column]), cell.value]));
    const values = rows.map((row) => columns.map((column) => cells.get(JSON.stringify([row, column])) ?? null));
    const present: number[][] = [];
    const missing: number[][] = [];
    values.forEach((row, y) => row.forEach((value, x) => {
      if (finite(value)) present.push([x, y, value]);
      else missing.push([x, y, 0]);
    }));
    return { columns, rows, present, missing, values };
  }, [data]);

  const options = useCallback((theme: ChartTheme, compact: boolean): ChartOption => {
    let min = range?.[0] ?? grid.present.reduce((lowest, cell) => Math.min(lowest, cell[2]), Infinity);
    let max = range?.[1] ?? grid.present.reduce((highest, cell) => Math.max(highest, cell[2]), -Infinity);
    if (!finite(min) || !finite(max) || max <= min) {
      min = grid.present[0][2] - 1;
      max = grid.present[0][2] + 1;
    }

    const label = { show: true, color: theme.text, backgroundColor: theme.surface, borderRadius: 2,
      padding: 2, fontSize: compact ? 10 : 12 };
    const cellStyle = { borderColor: theme.surface, borderWidth: 2 };
    return {
      grid: { left: compact ? 60 : 92, right: 12, top: 12, bottom: 42 },
      xAxis: categoryAxis(theme, grid.columns, compact ? 26 : 54),
      yAxis: { ...categoryAxis(theme, grid.rows, compact ? 49 : 76), inverse: true },
      visualMap: [
        { show: false, min, max, seriesIndex: 0, dimension: 2,
          inRange: { color: [theme.elevated, theme.amber, theme.accent] } },
        { show: false, min: 0, max: 1, seriesIndex: 1, dimension: 2,
          inRange: { color: [theme.grid, theme.grid] } },
      ],
      tooltip: { trigger: "item" },
      series: [
        { type: "heatmap", name: valueLabel, data: grid.present,
          itemStyle: cellStyle,
          label: { ...label, formatter: ({ dataIndex }) => chartNumber(grid.present[dataIndex][2]) },
          tooltip: { formatter: ({ dataIndex }) => {
            const [x, y, value] = grid.present[dataIndex];
            return chartTooltip(`${grid.rows[y]} · ${grid.columns[x]}`, [[valueLabel, chartNumber(value)]]);
          } } },
        { type: "heatmap", silent: true, data: grid.missing, itemStyle: { ...cellStyle, color: theme.grid },
          label: { ...label, formatter: "—" } },
      ],
    };
  }, [grid, range, valueLabel]);

  if (!grid.present.length) return <EmptyState />;
  return (
    <figure className="chart-figure">
      <figcaption className="chart-summary">{summary} · {valueLabel}. A dash marks a missing reading.</figcaption>
      <EChart options={options} />
      <ChartTable caption={valueLabel} columns={["Period", ...grid.columns]}
        rows={grid.values.map((row, index) => [grid.rows[index], ...row.map(chartNumber)])} />
    </figure>
  );
}
