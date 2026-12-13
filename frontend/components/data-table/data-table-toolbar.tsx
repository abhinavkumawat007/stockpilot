import type { RowData, Table } from "@tanstack/react-table";
import { Button } from "@/components/ui/button";
import { ColumnVisibility } from "./column-visibility";
import { FilterBar } from "./filter-bar";
import { SearchInput } from "./search-input";
import type { TableFilter } from "./types";

export function DataTableToolbar<T extends RowData>({ table, search, filters, onReset }: {
  table: Table<T>;
  search: string;
  filters: readonly TableFilter[];
  onReset: () => void;
}) {
  const hasFilters = Boolean(search || table.getState().columnFilters.length);
  return (
    <div className="data-table-toolbar">
      <SearchInput value={search} onChange={table.setGlobalFilter} />
      <FilterBar table={table} filters={filters} />
      <Button variant="ghost" onClick={onReset} disabled={!hasFilters}>Clear filters</Button>
      <ColumnVisibility table={table} />
    </div>
  );
}
