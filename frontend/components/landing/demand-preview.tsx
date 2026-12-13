"use client";

import { useCallback, useState } from "react";
import type { ForecastPoint } from "@/components/charts/advanced-types";
import { ChartLegend, ChartTable } from "@/components/charts/chart-details";
import { EChart } from "@/components/charts/e-chart";
import { forecastLines } from "@/components/charts/forecast-lines";
import { chartDate, chartNumber } from "@/components/charts/format";
import type { ChartTheme } from "@/components/charts/theme";
import type { ChartOption } from "@/components/charts/types";

type PreviewProps = {
  points: readonly ForecastPoint[];
  leadTime: number;
  demand: number;
  active: boolean;
};

// A fixed scale makes a change in demand visible. The largest possible sample day is 33 units.
const ceiling = 35;
const ticks = [0, 10, 20, 30];

function periodLabel(index: number, start: number, end: number) {
  return index < start ? "History" : index < end ? "Scenario · Lead time" : "Scenario";
}

function Inspector({ points, start, end }: Pick<PreviewProps, "points"> & { start: number; end: number }) {
  const [index, setIndex] = useState(start);
  const [visible, setVisible] = useState(false);
  const day = points[index];
  const units = day.actual ?? day.predicted;
  const value = chartNumber(units);
  const period = periodLabel(index, start, end);
  const position = (index + 0.5) / points.length * 100;

  return (
    <>
      <input className="demo-inspector" type="range" aria-label="Inspect daily demand"
        min={0} max={points.length - 1} value={index}
        aria-valuetext={`${chartDate(day.timestamp)}, ${period}, ${value} units`}
        onFocus={() => setVisible(true)} onBlur={() => setVisible(false)}
        onKeyDown={(event) => setVisible(event.key !== "Escape")}
        onChange={(event) => { setIndex(event.target.valueAsNumber); setVisible(true); }}
        onPointerMove={(event) => {
          if (event.pointerType !== "mouse" || event.buttons) return;
          const hovered = Math.floor(event.nativeEvent.offsetX / event.currentTarget.clientWidth * points.length);
          setIndex(Math.max(0, Math.min(points.length - 1, hovered)));
          setVisible(true);
        }}
        onPointerLeave={() => setVisible(false)} />
      {visible && (
        <div className="demo-cursor" data-high={units != null && units > ceiling / 2} aria-hidden>
          <i style={{ left: `${position}%` }} />
          <div style={{ left: `clamp(0px, ${position}% - 5rem, 100% - 10rem)` }}>
            <span>{period}</span>
            {chartDate(day.timestamp, true)} · <strong>{value} units</strong>
          </div>
        </div>
      )}
    </>
  );
}

export function DemandPreview({ points, leadTime, demand, active }: PreviewProps) {
  const start = points.findIndex((day) => day.predicted != null);
  const end = start + leadTime;
  const date = (index: number) => chartDate(points[index].timestamp, true);
  const windowLabel = `${date(start)} – ${date(end - 1)}`;
  const options = useCallback((theme: ChartTheme, compact: boolean): ChartOption => {
    // Join the dashed line to the last observed point only in the drawing.
    const drawing = points.map((day, index) => index === start - 1 ? { ...day, predicted: day.actual } : day);
    const [past, future] = forecastLines(drawing, theme);
    return {
      grid: { top: 0, bottom: 0, left: 0, right: 0 },
      xAxis: { type: "category", show: false, boundaryGap: true, data: points.map((day) => String(day.timestamp)) },
      yAxis: { type: "value", show: false, min: 0, max: ceiling },
      series: [
        { ...past, silent: true, showSymbol: false, lineStyle: { ...past.lineStyle, width: 2.5 },
          areaStyle: { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [
            { offset: 0, color: theme.accent }, { offset: 1, color: theme.surface },
          ] }, opacity: 0.25 } },
        { ...future, silent: true, name: "Scenario", showAllSymbol: true, symbolSize: compact ? 5 : 7 },
      ],
    };
  }, [points, start]);

  function path(from: number, to: number) {
    return points.slice(from, to).map((point, i) =>
      `${from + i + 0.5},${ceiling - (point.actual ?? point.predicted ?? 0)}`).join(" ");
  }

  return (
    <figure className="demo-preview">
      <figcaption>
        <svg viewBox="-80 -6 160 173" width="40" height="44" aria-hidden><use href="#selected-parcel" /></svg>
        <div>
          <h3>Daily demand</h3>
          <p>Illustrative data · Units per day</p>
        </div>
        <span className="sr-only">
          Sample history from {date(0)} to {date(start - 1)}, followed by an illustrative scenario through {date(points.length - 1)}.
          The highlighted lead time covers {windowLabel}, totaling {chartNumber(demand)} units.
        </span>
      </figcaption>
      <ChartLegend items={[
        { mark: "solid", label: "History" }, { mark: "dashed", label: "Scenario" }, { mark: "band", label: "Lead time" },
      ]} />
      <div className="demo-display">
        <div className="demo-plot">
          <div className="demo-grid" aria-hidden>
            {ticks.map((value) => <span key={value} style={{ bottom: `${value / ceiling * 100}%` }}>{value}</span>)}
            {[0, 7, 14, 21, 27].map((index) => (
              <time key={index} style={{ left: `${(index + 0.5) / points.length * 100}%` }}>{date(index)}</time>
            ))}
            <div className="demo-horizon" style={{ left: `${start / points.length * 100}%`, width: `${leadTime / points.length * 100}%` }}>
              <b>{leadTime}d</b>
            </div>
          </div>
          <svg className="demo-static" viewBox={`0 0 ${points.length} ${ceiling}`} preserveAspectRatio="none" fill="none" aria-hidden>
            <polyline points={path(0, start)} stroke="var(--chart-series)" />
            <polyline points={path(start - 1, points.length)} stroke="var(--chart-comparison)" strokeDasharray="6 4" />
          </svg>
          {active && <EChart options={options} lineOnly />}
          {active && <Inspector points={points} start={start} end={end} />}
        </div>
        <div className="demo-table">
          <p>Lead time <strong>{windowLabel}</strong></p>
          <ChartTable caption="Sample daily demand in units" columns={["Date (UTC)", "Period", "Units"]}
            rows={points.map((day, index) => [
              chartDate(day.timestamp), periodLabel(index, start, end),
              chartNumber(day.actual ?? day.predicted),
            ])} />
        </div>
      </div>
    </figure>
  );
}
