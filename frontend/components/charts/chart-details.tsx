import type { ReactNode } from "react";

export function ChartTable({ columns, rows, caption }: {
  columns: readonly string[];
  rows: readonly (readonly ReactNode[])[];
  caption: string;
}) {
  return (
    <details className="chart-data">
      <summary>View data table</summary>
      <div className="chart-table-scroll" tabIndex={0} role="region" aria-label={caption}>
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
      </div>
    </details>
  );
}

export function ChartLegend({ items }: {
  items: readonly { label: string; mark: "solid" | "dashed" | "band" | "point" }[];
}) {
  return (
    <ul className="chart-key" aria-label="Chart legend">
      {items.map(({ label, mark }) => <li key={label}><span aria-hidden data-mark={mark} />{label}</li>)}
    </ul>
  );
}
