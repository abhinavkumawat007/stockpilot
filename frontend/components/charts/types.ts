import type { ComposeOption } from "echarts/core";
import type { BarSeriesOption, LineSeriesOption, PieSeriesOption } from "echarts/charts";
import type { GridComponentOption, TooltipComponentOption } from "echarts/components";

export type ChartOption = ComposeOption<
  BarSeriesOption | LineSeriesOption | PieSeriesOption | GridComponentOption | TooltipComponentOption
>;

export type ChartPoint = Readonly<{ label: string; value: number }>;

export type ChartProps = {
  data: readonly ChartPoint[];
  /** Describe the main trend or comparison, including the timeframe when relevant. */
  summary: string;
  /** Label for the numerical column, including its unit. */
  valueLabel: string;
};
