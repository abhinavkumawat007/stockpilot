import type { ChartDescription, LabeledValue } from "./advanced-types";
import { ChartTable } from "./chart-details";
import { chartNumber, finite } from "./format";

const width = 144;
const height = 34;
const inset = 3;

export function Sparkline({ data, summary, valueLabel, showTable = true }: ChartDescription & {
  data: readonly LabeledValue[];
  showTable?: boolean;
}) {
  const values = data.map(({ value }) => value).filter(finite);
  if (!values.length) return <span className="sr-only">No trend data</span>;

  const low = values.reduce((min, value) => Math.min(min, value));
  const high = values.reduce((max, value) => Math.max(max, value));
  const points = data.map(({ value }, index) => finite(value) ? {
    x: data.length === 1 ? width / 2 : inset + index / (data.length - 1) * (width - 2 * inset),
    y: low === high ? height / 2 : height - inset - (value - low) / (high - low) * (height - 2 * inset),
  } : null);
  const path = points.map((point, index) => point
    ? `${points[index - 1] ? "L" : "M"}${point.x.toFixed(2)} ${point.y.toFixed(2)}`
    : "").join(" ");

  return (
    <figure className={showTable ? "chart-sparkline" : undefined}>
      <figcaption className="sr-only">
        {summary}
        {!showTable && ` (${valueLabel}). ${data.map(({ label, value }) => `${label} ${chartNumber(value)}`).join(", ")}`}
      </figcaption>
      <svg className="sparkline-trace" viewBox={`0 0 ${width} ${height}`} width={width} height={height} aria-hidden>
        <path d={path} fill="none" stroke="var(--chart-series)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
        {points.map((point, index) => point && <circle key={index} cx={point.x} cy={point.y} r="2" fill="var(--chart-series)" />)}
      </svg>
      {showTable && (
        <ChartTable caption={summary} columns={["Period", valueLabel]}
          rows={data.map(({ label, value }) => [label, chartNumber(value)])} />
      )}
    </figure>
  );
}
