import { useCallback, useMemo } from "react";
import type { LineSeriesOption } from "echarts/charts";
import { EChart } from "@/components/charts/e-chart";
import { chartDate } from "@/components/charts/format";
import type { ChartTheme } from "@/components/charts/theme";
import type { ChartOption } from "@/components/charts/types";
import { ChartCard } from "@/components/dashboard";
import { Select } from "@/components/ui/input";
import type { Ready, Series } from "./studio";

// Only plotting coordinates use floating point. The tooltip and table retain the API strings.
function point(exact: string) {
  const [n, d = "1"] = exact.split("/");
  return Number(n) / Number(d);
}
const compactNumber = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });

function Plot({ lines }: { lines: Series[] }) {
  const options = useCallback((theme: ChartTheme, compact: boolean): ChartOption => {
    const days = lines[0].value.days;
    const series: LineSeriesOption[] = [];
    const colors = [theme.accent, theme.info, theme.success, theme.text];
    const symbols = ["circle", "diamond", "triangle", "rect"];
    for (const [index, line] of lines.entries()) {
      const style = line.style;
      const color = colors[style];
      const daily = line.value.days;
      const first = daily.findIndex(d => d.negative);
      const base: LineSeriesOption = { type: "line", symbol: symbols[style], symbolSize: 5, itemStyle: { color },
        lineStyle: { color, width: index ? 2 : 2.6 }, emphasis: { disabled: true }, z: 4 };
      series.push({ ...base, data: daily.map((day, i) => first >= 0 && i > first ? null : point(day.net_coverage)) });
      if (first >= 0) series.push({ ...base, lineStyle: { color, width: 2, type: "dashed" },
        data: daily.map((day, i) => i < first ? null : point(day.net_coverage)) });
      for (const hypothetical of [false, true]) {
        const data = daily.map(day => (hypothetical ? day.hypothetical_inbound > 0 : day.confirmed_inbound !== "0") ? point(day.net_coverage) : null);
        if (!data.some(x => x !== null)) continue;
        series.push({ type: "line", symbol: hypothetical ? "diamond" : "rect", symbolSize: 9,
          symbolOffset: [0, hypothetical ? 10 : -10], lineStyle: { opacity: 0 }, itemStyle: {
            color: hypothetical ? theme.amber : theme.success, borderColor: theme.surface, borderWidth: 1,
          }, data, z: 6 });
      }
    }
    series.push({ type: "line", symbol: "none", data: days.map(() => 0),
      lineStyle: { width: 1.5, color: theme.danger }, silent: true });
    if (days[0].safety_stock_units) series.push({ type: "line", symbol: "none", silent: true,
      lineStyle: { color: theme.label, type: "dotted", width: 2 }, data: days.map(d => d.safety_stock_units) });
    return {
      grid: { top: 20, right: compact ? 22 : 24, bottom: 34, left: compact ? 42 : 56 },
      tooltip: { trigger: "axis", axisPointer: { type: "line" }, textStyle: { fontSize: 11, color: theme.text },
        formatter(params) {
          const i = (Array.isArray(params) ? params[0] : params)?.dataIndex;
          if (typeof i !== "number") return "";
          return [days[i].business_date + " UTC", "Buffer " + days[i].safety_stock_units, ...lines.flatMap((line, j) => {
            const day = line.value.days[i];
            return [(j ? line.label[0] : "Baseline") + " net " + day.net_coverage + (day.conditional_after_deficit ? " *" : ""),
              "Sales " + day.expected_sales + " · In " + day.confirmed_inbound + " · Test " + day.hypothetical_inbound];
          })].join("\n");
        } },
      xAxis: { type: "category", boundaryGap: false, data: days.map(d => d.business_date),
        axisLabel: { color: theme.label, hideOverlap: true, fontSize: 11, interval: compact ? 8 : 3,
          formatter: (value: string) => chartDate(Date.parse(value), true) }, axisTick: { show: false },
        axisLine: { show: false } },
      yAxis: { type: "value", splitNumber: 5, axisLabel: { color: theme.label, fontSize: 11, hideOverlap: true,
        formatter: (n: number) => compactNumber.format(n) }, splitLine: { lineStyle: { color: theme.grid } } },
      series,
    };
  }, [lines]);
  return <EChart options={options} />;
}

type ChartProps = { report: Ready; names: string[]; selected: number; select: (value: number) => void };

export function useLines(report: Ready, names: string[], selected: number) {
  return useMemo(() => [{ label: "Baseline", style: 0, value: report.baseline },
    ...report.comparisons.flatMap((c, i) => selected === -1 || i + 1 === selected ? [{ label: names[i], style: i + 1, value: c.projection }] : [])],
  [report, names, selected]);
}

export function CoverageChart({ report, names, selected, select }: ChartProps) {
  const lines = useLines(report, names, selected);
  const { readiness: r } = report.evidence;
  const days = report.baseline.days;
  return <ChartCard title="Projected Net Coverage" className="plan-chart"
    description={`${r.base_unit} · ${days[0].business_date} – ${days[27].business_date} UTC`}
    actions={!!names.length && <Select label="Chart comparison" value={selected} onChange={e => select(Number(e.target.value))}>
      <option value={0}>Baseline only</option>
      {names.map((n, i) => <option key={i} value={i + 1}>Baseline + {n}</option>)}
      {names.length > 1 && <option value={-1}>All scenarios</option>}
    </Select>}>
    <figure aria-label="28 days of projected coverage">
      <div className="plan-key">{lines.map((line, i) => <span key={i} data-line={line.style}>{["●","◆","▲","■"][line.style]} {line.label}</span>)}
        <span className="plan-zero">━ Zero</span><span>┈ Buffer {days[0].safety_stock_units}</span>
        {lines.some(l => l.value.days.some(d => d.confirmed_inbound !== "0")) && <span className="plan-in">■ Confirmed in</span>}
        {lines.some(l => l.value.hypothetical_arrival) && <span className="plan-warning">◆ What-if in</span>}</div>
      <Plot lines={lines}/>
      <figcaption className="sales-note">{lines.map(l => <div key={l.label}><strong>{l.label}</strong> · First deficit {l.value.first_negative_date ?? "none"} · Lowest {l.value.minimum_net_coverage} · Day 28 {l.value.ending_net_coverage}</div>)}
        <p>Below zero means a modeled supply deficit. Dashed lines (*) after a deficit are conditional. Lost sales or backorders are unknown.</p>
        <a className="plan-link" href="#coverage-days">Daily values ↓</a>
      </figcaption>
    </figure>
  </ChartCard>;
}

export function DailyTable({ report, names, selected }: Omit<ChartProps, "select">) {
  const lines = useLines(report, names, selected);
  return <ChartCard title="Daily coverage" description="Matches the chart selection · UTC · Scroll for all dates and columns">
    <div className="plan-scroll" tabIndex={0} role="region" aria-label="Daily projection data">
      <table><caption className="sr-only">28 forecast dates in {report.evidence.readiness.base_unit}</caption>
        <thead><tr>{["Date", "Case", "Expected sales", "Confirmed in", "What-if in", "Net coverage", "Flags"].map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{report.baseline.days.map((base, i) => lines.map(line => {
          const d = line.value.days[i];
          return <tr key={base.business_date + line.label}>
            <th scope="row">{d.business_date}</th><td>{line.label}</td>
            <td>{d.expected_sales}</td><td>{d.confirmed_inbound}</td><td>{d.hypothetical_inbound}</td>
            <td className={d.negative ? "plan-zero" : ""}>{d.net_coverage}</td>
            <td>{[d.negative && "Deficit", d.below_safety_stock && "Below buffer", d.conditional_after_deficit && "Conditional"].filter(Boolean).join(" · ") || "—"}</td>
          </tr>;
        }))}</tbody>
      </table>
    </div>
  </ChartCard>;
}
