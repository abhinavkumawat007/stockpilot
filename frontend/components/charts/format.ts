const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 6 });
const shortDate = new Intl.DateTimeFormat("en-US", { day: "numeric", month: "short", timeZone: "UTC" });
const longDate = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" });

export function finite(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function chartNumber(value: number | null | undefined) {
  return finite(value) ? number.format(value) : "Missing";
}

/** Format an epoch timestamp consistently on the server and in the browser. */
export function chartDate(timestamp: number, short = false) {
  return (short ? shortDate : longDate).format(timestamp);
}

/** Build text for ECharts rich-text tooltips using the same formatting as chart tables. */
export function chartTooltip(title: string, entries: readonly (readonly [string, string])[]) {
  return [title, ...entries.map(([label, value]) => label + ": " + value)].join("\n");
}
