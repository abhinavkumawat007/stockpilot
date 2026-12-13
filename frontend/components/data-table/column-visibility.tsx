import type { RowData, Table } from "@tanstack/react-table";
import { Columns3 } from "lucide-react";
import { Checkbox } from "@/components/ui/checkbox";

export function ColumnVisibility<T extends RowData>({ table }: { table: Table<T> }) {
  const columns = table.getAllLeafColumns();
  const visibleCount = columns.filter((column) => column.getIsVisible()).length;
  if (!columns.some((column) => column.getCanHide())) return null;

  return (
    <details className="data-table-columns">
      <summary><Columns3 size={16} aria-hidden /> Columns</summary>
      <fieldset>
        <legend className="sr-only">Visible columns</legend>
        {columns.map((column) => (
          <Checkbox key={column.id}
            label={typeof column.columnDef.header === "string" ? column.columnDef.header : column.id}
            checked={column.getIsVisible()}
            disabled={!column.getCanHide() || (column.getIsVisible() && visibleCount === 1)}
            onChange={column.getToggleVisibilityHandler()} />
        ))}
      </fieldset>
    </details>
  );
}
