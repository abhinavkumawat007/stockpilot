"use client";

import { useCallback, useMemo, useState } from "react";
import type { CustomSeriesOption } from "echarts/charts";
import { EmptyState } from "@/components/dashboard/states";
import { Select } from "@/components/ui/input";
import { categoryAxis, valueAxis } from "./axes";
import type { ChartDescription, ForecastPoint } from "./advanced-types";
import { ChartLegend, ChartTable } from "./chart-details";
import { EChart } from "./e-chart";
import { forecastLines } from "./forecast-lines";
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

type Series = "actual" | "predicted" | "interval";

export function ForecastChart({ data, summary, valueLabel, reporting }: ChartDescription & {
  data: readonly ForecastPoint[];
  /** Use the host's historical range and expose plot visibility controls. */
  reporting?: { historyLabel: string; forecastLabel: string; unitAxis?: boolean; forecastStart?: number };
}) {
  const [recent, setRecent] = useState(false);
  const [hidden, setHidden] = useState<ReadonlySet<Series>>(() => new Set());
  const historyLabel = reporting?.historyLabel ?? "History";
  const forecastLabel = reporting?.forecastLabel ?? "Forecast";
  const unitAxis = reporting?.unitAxis;
  const start = reporting?.forecastStart;
  const ordered = useMemo(() => data
    .filter(({ timestamp }) => Number.isFinite(new Date(timestamp).getTime()))
    .sort((a, b) => a.timestamp - b.timestamp), [data]);
  const visible = useMemo(() => recent ? ordered.slice(-7) : ordered, [ordered, recent]);
  const showInterval = ordered.some(validInterval);
  const hasHistory = visible.some((point) => point.actual !== undefined);
  const historyColumn = !reporting || hasHistory;
  const forecastColumn = !reporting || visible.some((point) => point.predicted !== undefined);
  const cutoff = start === undefined || !hasHistory ? -1 : visible.findIndex(({ timestamp }) => timestamp === start);

  function legendToggle(series: Series) {
    if (!reporting) return undefined;
    return {
      pressed: !hidden.has(series),
      flip: () => setHidden((current) => {
        const next = new Set(current);
        if (!next.delete(series)) next.add(series);
        return next;
      }),
    };
  }

  function cell(value: number | null | undefined) {
    return reporting && value === undefined ? "Outside period" : unitAxis && finite(value) ? String(value) : chartNumber(value);
  }

  const options = useCallback((theme: ChartTheme, compact: boolean): ChartOption => {
    const axis = categoryAxis(theme, visible.map(({ timestamp }) => String(timestamp)), compact ? 48 : 72);
    const [history, forecast] = forecastLines(visible, theme);
    return {
      grid: { left: 48, right: 24, top: unitAxis ? 38 : 20, bottom: 36 },
      xAxis: { ...axis,
        boundaryGap: false,
        splitLine: cutoff >= 0 ? {
          show: true,
          showMinLine: false,
          showMaxLine: cutoff === visible.length - 1,
          interval: (index: number) => index === cutoff,
          lineStyle: { color: theme.label, type: "dashed" },
        } : undefined,
        axisLabel: {
          ...axis.axisLabel,
          formatter: (value: string) => chartDate(Number(value), true),
        },
      },
      yAxis: unitAxis ? { ...valueAxis(theme), name: "Units sold", nameLocation: "end",
        nameTextStyle: { color: theme.label, align: "left", padding: [0, 0, 0, -38] },
        axisLabel: { ...valueAxis(theme).axisLabel, formatter: (v: number) => Intl.NumberFormat("en", { notation: "compact" }).format(v) } } : valueAxis(theme),
      tooltip: {
        trigger: "axis",
        formatter: (params) => {
          const item = Array.isArray(params) ? params[0] : params;
          const point = item && visible[item.dataIndex];
          if (!point) return "";
          const bounds = hidden.has("interval") ? undefined : validInterval(point);
          return chartTooltip(chartDate(point.timestamp), [
            ...(historyColumn && !hidden.has("actual") && (cutoff < 0 || point.actual !== undefined)
              ? [[historyLabel, chartNumber(point.actual)] as const] : []),
            ...(forecastColumn && !hidden.has("predicted") && (cutoff < 0 || point.predicted !== undefined)
              ? [[forecastLabel, unitAxis && finite(point.predicted) ? String(point.predicted) : chartNumber(point.predicted)] as const] : []),
            ...(bounds ? [["Interval", bounds.map(chartNumber).join(" to ")] as const] : []),
          ]);
        },
      },
      series: [
        ...(showInterval && !hidden.has("interval") ? [intervalBand(visible, theme)] : []),
        ...(historyColumn && !hidden.has("actual") ? [history] : []),
        ...(forecastColumn && !hidden.has("predicted") ? [forecast] : []),
      ],
    };
  }, [unitAxis, visible, showInterval, cutoff, hidden, historyColumn, forecastColumn, historyLabel, forecastLabel]);

  if (!ordered.some((point) => finite(point.actual) || finite(point.predicted))) return <EmptyState />;

  return (
    <figure className="chart-figure">
      <figcaption className="chart-summary">{summary} · {valueLabel}</figcaption>
      {!reporting && ordered.length > 7 && (
        <div className="chart-range">
          <Select label="Date range" value={recent ? "recent" : "all"} onChange={(event) => setRecent(event.target.value === "recent")}>
            <option value="all">All dates</option>
            <option value="recent">Latest 7 dates</option>
          </Select>
        </div>
      )}
      {start !== undefined && <p className="chart-summary forecast-cutoff">Forecast starts {chartDate(start)}</p>}
      <ChartLegend items={[
        ...(historyColumn ? [{ label: historyLabel, mark: "solid", toggle: legendToggle("actual") } as const] : []),
        ...(forecastColumn ? [{ label: forecastLabel, mark: "dashed", toggle: legendToggle("predicted") } as const] : []),
        ...(showInterval ? [{
          label: reporting ? "Prediction bounds" : "Prediction interval", mark: "band", toggle: legendToggle("interval"),
        } as const] : []),
      ]} />
      <EChart options={options} />
      <ChartTable caption={`${valueLabel} by date`}
        columns={["Date (UTC)", ...(historyColumn ? [historyLabel] : []), ...(forecastColumn ? [forecastLabel] : []),
          ...(showInterval ? ["Lower", "Upper"] : [])]}
        rows={visible.map((point) => {
          const bounds = validInterval(point);
          const bound = (value: number | undefined) => cell(point.predicted === undefined ? undefined : value ?? null);
          return [chartDate(point.timestamp), ...(historyColumn ? [cell(point.actual)] : []),
            ...(forecastColumn ? [cell(point.predicted)] : []), ...(showInterval ? [bound(bounds?.[0]), bound(bounds?.[1])] : [])];
        })}
      />
    </figure>
  );
}
