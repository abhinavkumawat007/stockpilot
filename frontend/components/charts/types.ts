import type { ComposeOption } from "echarts/core";
import type { BarSeriesOption, CustomSeriesOption, HeatmapSeriesOption, LineSeriesOption, PieSeriesOption, ScatterSeriesOption } from "echarts/charts";
import type { GridComponentOption, TooltipComponentOption, VisualMapComponentOption } from "echarts/components";

export type ChartOption = ComposeOption<
  BarSeriesOption | CustomSeriesOption | HeatmapSeriesOption | LineSeriesOption | PieSeriesOption | ScatterSeriesOption
  | GridComponentOption | TooltipComponentOption | VisualMapComponentOption
>;

export type ChartPoint = Readonly<{ label: string; value: number }>;

export type ChartProps = {
  data: readonly ChartPoint[];
  /** Describe the main trend or comparison, including the timeframe when relevant. */
  summary: string;
  /** Label for the numerical column, including its unit. */
  valueLabel: string;
};
