"use client";

import {
  flexRender, functionalUpdate, getCoreRowModel, getFilteredRowModel, getPaginationRowModel,
  getSortedRowModel, useReactTable,
  type ColumnDef, type OnChangeFn, type RowSelectionState, type Updater,
} from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useState, type ReactNode } from "react";
import { EmptyState, ErrorState } from "@/components/dashboard/states";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { ScrollRegion } from "@/components/ui/scroll-region";
import { Tooltip } from "@/components/ui/tooltip";
import { DataTablePagination } from "./data-table-pagination";
import { DataTableToolbar } from "./data-table-toolbar";
import { TableSkeleton } from "./table-skeleton";
import type { DataTableQuery, DataTableServer, TableFilter } from "./types";
import "./data-table.css";

type DataTableProps<T> = {
  label: string;
  data: T[];
  columns: ColumnDef<T>[];
  getRowId: (row: T) => string;
  getRowLabel?: (row: T) => string;
  filters?: readonly TableFilter[];
  pageSizes?: readonly number[];
  server?: DataTableServer;
  selection?: { value: RowSelectionState; onChange: OnChangeFn<RowSelectionState> };
  selectable?: boolean;
  loading?: boolean;
  error?: string;
  onRetry?: () => void;
  emptyState?: ReactNode;
  searchLabel?: string;
  toolbarControls?: ReactNode;
};

const defaultPageSizes = [10, 25, 50];

export function DataTable<T>({
  label, data, columns, getRowId, getRowLabel, filters = [], pageSizes = defaultPageSizes,
  server, selection, selectable = true, loading, error, onRetry, emptyState, searchLabel, toolbarControls,
}: DataTableProps<T>) {
  const [localQuery, setLocalQuery] = useState<DataTableQuery>(() => ({
    sorting: [], columnFilters: [], globalFilter: "", pagination: { pageIndex: 0, pageSize: pageSizes[0] ?? 10 },
  }));
  const [localSelection, setLocalSelection] = useState<RowSelectionState>({});
  const query = server?.query ?? localQuery;
  const setQuery = server?.onQueryChange ?? setLocalQuery;
  const rowSelection = selection?.value ?? localSelection;

  function updateQuery<K extends keyof DataTableQuery>(key: K, update: Updater<DataTableQuery[K]>) {
    setQuery((previous) => ({
      ...previous,
      pagination: { ...previous.pagination, pageIndex: 0 },
      [key]: functionalUpdate(update, previous[key]),
    }));
  }

  const table = useReactTable({
    data, columns, getRowId,
    state: { ...query, rowSelection },
    onSortingChange: (update) => updateQuery("sorting", update),
    onGlobalFilterChange: (update: Updater<string>) => updateQuery("globalFilter", update),
    onColumnFiltersChange: (update) => updateQuery("columnFilters", update),
    onPaginationChange: (update) => updateQuery("pagination", update),
    onRowSelectionChange: selection?.onChange ?? setLocalSelection,
    enableMultiSort: false,
    enableRowSelection: selectable,
    globalFilterFn: "includesString",
    getColumnCanGlobalFilter: (column) => Boolean(column.accessorFn),
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    manualSorting: Boolean(server),
    manualFiltering: Boolean(server),
    manualPagination: Boolean(server),
    rowCount: server?.rowCount,
  });

  const rows = table.getRowModel().rows;
  const groups = table.getHeaderGroups();
  const selected = Object.values(rowSelection).filter(Boolean).length;
  const hasFilters = Boolean(query.globalFilter || query.columnFilters.length);

  return (
    <section className="data-table-shell" aria-label={label}>
      <DataTableToolbar table={table} search={query.globalFilter} searchLabel={searchLabel}
        filters={filters} controls={toolbarControls} onReset={() => {
        setQuery((previous) => ({
          ...previous, columnFilters: [], globalFilter: "", pagination: { ...previous.pagination, pageIndex: 0 },
        }));
      }} />
      {selectable && selected > 0 && (
        <div className="data-table-selection">
          <span role="status">{selected} selected</span>
          <Button variant="ghost" onClick={() => table.resetRowSelection(true)}>Clear selection</Button>
        </div>
      )}
      {loading ? <TableSkeleton columns={table.getVisibleLeafColumns().length + Number(selectable)} /> :
        error ? <ErrorState title="Unable to load rows" description={error}
          action={onRetry && <Button variant="outline" onClick={onRetry}>Retry</Button>} /> :
        rows.length === 0 ? (emptyState ?? <EmptyState title={hasFilters ? "No matching rows" : "No rows available"}
          description={hasFilters ? "Try a different search or filter." : undefined} />) : (
          <ScrollRegion className="data-table-scroll" label={label + " scroll area"}>
            <table>
              <caption className="sr-only">{label}</caption>
              <thead>
                {groups.map((group, groupIndex) => (
                  <tr key={group.id}>
                    {selectable && groupIndex === 0 && (
                      <th scope="col" className="data-table-check" rowSpan={groups.length}>
                        <Checkbox label="" aria-label="Select all rows on this page" checked={table.getIsAllPageRowsSelected()}
                          ref={(input) => { if (input) input.indeterminate = table.getIsSomePageRowsSelected(); }}
                          onChange={table.getToggleAllPageRowsSelectedHandler()} />
                      </th>
                    )}
                    {group.headers.map((header) => {
                      const column = header.column;
                      const sort = column.getIsSorted();
                      const canSort = !header.isPlaceholder && !header.subHeaders.length && column.getCanSort();
                      const name = flexRender(column.columnDef.header, header.getContext());
                      const Icon = sort === "asc" ? ArrowUp : sort === "desc" ? ArrowDown : ArrowUpDown;
                      return (
                        <th key={header.id} colSpan={header.colSpan}
                          scope={header.subHeaders.length ? "colgroup" : "col"}
                          aria-sort={canSort && sort ? sort === "asc" ? "ascending" : "descending" : undefined}>
                          {header.isPlaceholder ? null : canSort ? (
                            <Tooltip content="Toggle column sort">
                              <Button variant="ghost" className="data-table-sort" onClick={column.getToggleSortingHandler()}>
                                {name} <Icon size={14} aria-hidden />
                              </Button>
                            </Tooltip>
                          ) : name}
                        </th>
                      );
                    })}
                  </tr>
                ))}
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.id} data-selected={row.getIsSelected() || undefined}>
                    {selectable && (
                      <td className="data-table-check">
                        <Checkbox label="" aria-label={"Select " + (getRowLabel?.(row.original) ?? row.id)}
                          checked={row.getIsSelected()} onChange={row.getToggleSelectedHandler()} />
                      </td>
                    )}
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollRegion>
        )}
      {!loading && !error && <DataTablePagination table={table} pageSizes={pageSizes} />}
    </section>
  );
}
