import type { ColumnFiltersState, OnChangeFn, PaginationState, SortingState } from "@tanstack/react-table";

export type DataTableQuery = {
  sorting: SortingState;
  globalFilter: string;
  columnFilters: ColumnFiltersState;
  pagination: PaginationState;
};

export type DataTableServer = {
  query: DataTableQuery;
  onQueryChange: OnChangeFn<DataTableQuery>;
  /** Total matching rows across all pages. */
  rowCount: number;
};

export type TableFilter = {
  columnId: string;
  label: string;
  options: readonly { value: string; label: string }[];
};
