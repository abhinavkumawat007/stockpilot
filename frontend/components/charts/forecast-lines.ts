import type { LineSeriesOption } from "echarts/charts";
import type { ForecastPoint } from "./advanced-types";
import { finite } from "./format";
import type { ChartTheme } from "./theme";

export function forecastLines(points: readonly ForecastPoint[], theme: ChartTheme): [LineSeriesOption, LineSeriesOption] {
  return [
    { type: "line", name: "History", data: points.map(({ actual }) => finite(actual) ? actual : null),
      connectNulls: false, symbol: "circle", symbolSize: 5, itemStyle: { color: theme.accent },
      lineStyle: { color: theme.accent, width: 2 } },
    { type: "line", name: "Forecast", data: points.map(({ predicted }) => finite(predicted) ? predicted : null),
      connectNulls: false, symbol: "diamond", symbolSize: 7, itemStyle: { color: theme.amber },
      lineStyle: { color: theme.amber, type: "dashed", width: 2 } },
  ];
}
