import { Skeleton } from "@/components/ui/skeleton";

export function TableSkeleton({ columns = 5, rows = 4 }: { columns?: number; rows?: number }) {
  return (
    <div className="data-table-skeleton" role="status">
      <span className="sr-only">Loading rows</span>
      <div className="data-table-scroll" aria-hidden>
        <div className="data-table-skeleton-grid" style={{ gridTemplateColumns: `repeat(${columns}, minmax(5rem, 1fr))` }}>
          {Array.from({ length: columns * rows }, (_, index) => <Skeleton key={index} />)}
        </div>
      </div>
    </div>
  );
}
