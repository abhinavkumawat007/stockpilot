import type { ChartOption } from "./types";

export function readChartTheme(element: HTMLElement) {
  const style = getComputedStyle(element);
  const token = (name: string) => style.getPropertyValue(name).trim();
  return {
    fontFamily: style.fontFamily,
    info: token("--info"),
    success: token("--success"),
    danger: token("--danger"),
    accent: token("--chart-series"),
    amber: token("--chart-comparison"),
    grid: token("--chart-grid"),
    label: token("--chart-label"),
    text: token("--text"),
    surface: token("--surface"),
    elevated: token("--elevated"),
    border: token("--border-strong"),
  };
}

export type ChartTheme = ReturnType<typeof readChartTheme>;

export function chartTheme(theme: ChartTheme): ChartOption {
  return {
    backgroundColor: "transparent",
    textStyle: { fontFamily: theme.fontFamily, color: theme.text, fontSize: 12 },
    tooltip: {
      confine: true,
      renderMode: "richText",
      backgroundColor: theme.elevated,
      borderColor: theme.border,
      borderWidth: 1,
      padding: [8, 11],
      textStyle: { fontFamily: theme.fontFamily, color: theme.text, fontSize: 12 },
      transitionDuration: 0,
    },
  };
}
