import type { RowData, Table } from "@tanstack/react-table";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";

const countFormat = new Intl.NumberFormat("en-US");

export function DataTablePagination<T extends RowData>({ table, pageSizes }: {
  table: Table<T>;
  pageSizes: readonly number[];
}) {
  const { pageIndex, pageSize } = table.getState().pagination;
  const count = table.getRowCount();
  const first = pageIndex * pageSize + 1;
  const rendered = table.getRowModel().rows.length;
  const last = Math.min(first + rendered - 1, count);
  const range = rendered
    ? `${countFormat.format(first)}–${countFormat.format(last)} of ${countFormat.format(count)} rows`
    : `${countFormat.format(count)} matching rows`;
  const sizes = pageSizes.includes(pageSize) ? pageSizes : [pageSize, ...pageSizes];

  return (
    <div className="data-table-pagination">
      <span role="status">{count ? range : "0 rows"}</span>
      <div className="data-table-page-controls">
        <Select label="Rows per page" value={pageSize} onChange={(event) => table.setPageSize(Number(event.target.value))}>
          {sizes.map((size) => <option key={size} value={size}>{size}</option>)}
        </Select>
        <div className="data-table-page-buttons" role="group" aria-label="Pagination">
          <Button variant="outline" disabled={!table.getCanPreviousPage()} onClick={() => table.previousPage()}>
            <ChevronLeft size={16} aria-hidden /> Previous
          </Button>
          <Button variant="outline" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}>
            Next <ChevronRight size={16} aria-hidden />
          </Button>
        </div>
      </div>
    </div>
  );
}
