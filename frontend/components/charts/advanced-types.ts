export type ChartDescription = { summary: string; valueLabel: string };
export type ChartValue = number | null;
export type LabeledValue = Readonly<{ label: string; value: ChartValue }>;

export type ForecastPoint = Readonly<{
  /** Epoch milliseconds. */
  timestamp: number;
  actual?: ChartValue;
  predicted?: ChartValue;
  interval?: readonly [lower: number, upper: number];
}>;

export type HeatmapCell = Readonly<{ row: string; column: string; value: ChartValue }>;
export type EvaluationPoint = Readonly<{ label: string; actual: ChartValue; predicted: ChartValue }>;
