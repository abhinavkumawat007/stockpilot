import type { ReactNode } from "react";
import { ScrollRegion } from "@/components/ui/scroll-region";

export function ChartTable({ columns, rows, caption }: {
  columns: readonly string[];
  rows: readonly (readonly ReactNode[])[];
  caption: string;
}) {
  return (
    <details className="chart-data">
      <summary>View data table</summary>
      <ScrollRegion className="chart-table-scroll" label={caption}>
        <table>
          <caption className="sr-only">{caption}</caption>
          <thead><tr>{columns.map((name, index) => <th key={index} scope="col">{name}</th>)}</tr></thead>
          <tbody>{rows.map(([label, ...values], index) => (
            <tr key={index}>
              <th scope="row">{label}</th>
              {values.map((value, column) => <td key={column}>{value ?? "Missing"}</td>)}
            </tr>
          ))}</tbody>
        </table>
      </ScrollRegion>
    </details>
  );
}

export function ChartLegend({ items }: {
  items: readonly {
    label: string;
    mark: "solid" | "dashed" | "band" | "point";
    toggle?: { pressed: boolean; flip: () => void };
  }[];
}) {
  return (
    <ul className="chart-key" aria-label="Chart legend">
      {items.map(({ label, mark, toggle }) => (
        <li key={label}>
          {toggle ? (
            <button type="button" aria-pressed={toggle.pressed} onClick={toggle.flip}>
              <span aria-hidden data-mark={mark} />{label}
            </button>
          ) : <><span aria-hidden data-mark={mark} />{label}</>}
        </li>
      ))}
    </ul>
  );
}
