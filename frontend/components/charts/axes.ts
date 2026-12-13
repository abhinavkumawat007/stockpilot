import type { ChartTheme } from "./theme";

export function categoryAxis(theme: ChartTheme, labels: string[], width = 56) {
  return {
    type: "category" as const,
    data: labels,
    axisLabel: { color: theme.label, hideOverlap: true, overflow: "truncate" as const, width },
    axisTick: { show: false },
    axisLine: { lineStyle: { color: theme.grid } },
  };
}

export function valueAxis(theme: ChartTheme) {
  return {
    type: "value" as const,
    splitNumber: 4,
    axisLabel: { color: theme.label, hideOverlap: true },
    splitLine: { lineStyle: { color: theme.grid, type: "dashed" as const } },
  };
}
