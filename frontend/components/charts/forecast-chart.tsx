"use client";

import { useCallback, useMemo, useState } from "react";
import type { CustomSeriesOption } from "echarts/charts";
import { EmptyState } from "@/components/dashboard/states";
import { Select } from "@/components/ui/input";
import { categoryAxis, valueAxis } from "./axes";
import type { ChartDescription, ForecastPoint } from "./advanced-types";
import { ChartLegend, ChartTable } from "./chart-details";
import { EChart } from "./e-chart";
import { chartDate, chartNumber, chartTooltip, finite } from "./format";
import type { ChartTheme } from "./theme";
import type { ChartOption } from "./types";

function validInterval(point: ForecastPoint) {
  const bounds = point.interval;
  return bounds && finite(point.predicted) && finite(bounds[0]) && finite(bounds[1]) && bounds[0] <= bounds[1]
    ? bounds : undefined;
}

function intervalBand(data: readonly ForecastPoint[], theme: ChartTheme): CustomSeriesOption {
  const segments = data.flatMap((point, index) => {
    const bounds = validInterval(point);
    if (!bounds) return [];
    const next = data[index + 1];
    const nextBounds = next && validInterval(next);
    return [[index, ...bounds, nextBounds ? index + 1 : index, ...(nextBounds ?? bounds)]];
  });
  return {
    type: "custom", name: "Prediction interval", clip: true, silent: true, z: 1,
    tooltip: { show: false }, encode: { x: [0, 3], y: [1, 2, 4, 5] }, data: segments,
    renderItem: (_params, api) => {
      const start = api.value(0);
      const end = api.value(3);
      const points = [
        api.coord([start, api.value(1)]), api.coord([start, api.value(2)]),
        api.coord([end, api.value(5)]), api.coord([end, api.value(4)]),
      ];
      return start === end ? {
        type: "polyline", shape: { points: points.slice(0, 2) },
        style: { stroke: theme.amber, opacity: 0.45, lineWidth: 3 },
      } : {
        type: "polygon", shape: { points },
        style: { fill: theme.amber, opacity: 0.2 },
      };
    },
  };
}

export function ForecastChart({ data, summary, valueLabel }: ChartDescription & { data: readonly ForecastPoint[] }) {
  const [recent, setRecent] = useState(false);
  const ordered = useMemo(() => data
    .filter(({ timestamp }) => Number.isFinite(new Date(timestamp).getTime()))
    .sort((a, b) => a.timestamp - b.timestamp), [data]);
  const visible = useMemo(() => recent ? ordered.slice(-7) : ordered, [ordered, recent]);
  const showInterval = ordered.some(validInterval);
  const options = useCallback((theme: ChartTheme, compact: boolean): ChartOption => {
    const axis = categoryAxis(theme, visible.map(({ timestamp }) => String(timestamp)), compact ? 48 : 72);
    return {
      grid: { left: 48, right: 24, top: 20, bottom: 36 },
      xAxis: { ...axis,
        boundaryGap: false,
        axisLabel: {
          ...axis.axisLabel,
          formatter: (value: string) => chartDate(Number(value), true),
        },
      },
      yAxis: valueAxis(theme),
      tooltip: {
        trigger: "axis",
        formatter: (params) => {
          const item = Array.isArray(params) ? params[0] : params;
          const point = item && visible[item.dataIndex];
          if (!point) return "";
          const bounds = validInterval(point);
          return chartTooltip(chartDate(point.timestamp), [
            ["History", chartNumber(point.actual)],
            ["Forecast", chartNumber(point.predicted)],
            ...(bounds ? [["Interval", bounds.map(chartNumber).join(" to ")] as const] : []),
          ]);
        },
      },
      series: [
        ...(showInterval ? [intervalBand(visible, theme)] : []),
        { type: "line", name: "History", data: visible.map(({ actual }) => finite(actual) ? actual : null),
          connectNulls: false, symbol: "circle", symbolSize: 5, itemStyle: { color: theme.accent },
          lineStyle: { color: theme.accent, width: 2 } },
        { type: "line", name: "Forecast", data: visible.map(({ predicted }) => finite(predicted) ? predicted : null),
          connectNulls: false, symbol: "diamond", symbolSize: 7, itemStyle: { color: theme.amber },
          lineStyle: { color: theme.amber, type: "dashed", width: 2 } },
      ],
    };
  }, [visible, showInterval]);

  if (!ordered.some((point) => finite(point.actual) || finite(point.predicted))) return <EmptyState />;

  return (
    <figure className="chart-figure">
      <figcaption className="chart-summary">{summary} · {valueLabel}</figcaption>
      {ordered.length > 7 && (
        <div className="chart-range">
          <Select label="Date range" value={recent ? "recent" : "all"} onChange={(event) => setRecent(event.target.value === "recent")}>
            <option value="all">All dates</option>
            <option value="recent">Latest 7 dates</option>
          </Select>
        </div>
      )}
      <ChartLegend items={[
        { label: "History", mark: "solid" },
        { label: "Forecast", mark: "dashed" },
        ...(showInterval ? [{ label: "Prediction interval", mark: "band" } as const] : []),
      ]} />
      <EChart options={options} />
      <ChartTable caption={`${valueLabel} by date`}
        columns={["Date (UTC)", "History", "Forecast", ...(showInterval ? ["Lower", "Upper"] : [])]}
        rows={visible.map((point) => {
          const bounds = validInterval(point);
          return [chartDate(point.timestamp), chartNumber(point.actual), chartNumber(point.predicted),
            ...(showInterval ? [chartNumber(bounds?.[0]), chartNumber(bounds?.[1])] : [])];
        })}
      />
    </figure>
  );
}
