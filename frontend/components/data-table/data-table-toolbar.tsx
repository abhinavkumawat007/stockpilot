import type { RowData, Table } from "@tanstack/react-table";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { ColumnVisibility } from "./column-visibility";
import { FilterBar } from "./filter-bar";
import { SearchInput } from "./search-input";
import type { TableFilter } from "./types";

export function DataTableToolbar<T extends RowData>({ table, search, searchLabel, filters, controls, onReset }: {
  table: Table<T>;
  search: string;
  searchLabel?: string;
  filters: readonly TableFilter[];
  controls?: ReactNode;
  onReset: () => void;
}) {
  const hasFilters = Boolean(search || table.getState().columnFilters.length);
  return (
    <div className="data-table-toolbar">
      <SearchInput value={search} onChange={table.setGlobalFilter} label={searchLabel} />
      <FilterBar table={table} filters={filters} />
      {controls}
      <Button variant="ghost" onClick={onReset} disabled={!hasFilters}>Clear filters</Button>
      <ColumnVisibility table={table} />
    </div>
  );
}
