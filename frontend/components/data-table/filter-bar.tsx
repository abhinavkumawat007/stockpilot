import type { RowData, Table } from "@tanstack/react-table";
import { Select } from "@/components/ui/input";
import type { TableFilter } from "./types";

export function FilterBar<T extends RowData>({ table, filters }: {
  table: Table<T>;
  filters: readonly TableFilter[];
}) {
  return filters.map(({ columnId, label, options }) => {
    const column = table.getColumn(columnId);
    if (!column?.getCanFilter()) return null;
    return (
      <Select key={columnId} label={label} value={String(column.getFilterValue() ?? "")}
        onChange={(event) => column.setFilterValue(event.target.value || undefined)}>
        <option value="">All</option>
        {options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
      </Select>
    );
  });
}
