import { useEffect, useState } from "react";
import type { DataTableQuery } from "@/components/data-table/types";
import { errorText } from "./client";

const initialQuery: DataTableQuery = { sorting: [], columnFilters: [], globalFilter: "", pagination: { pageIndex: 0, pageSize: 10 } };
export function useRead<T>(key: string | null, version: number, load: (key: string, signal: AbortSignal) => Promise<T>, delay = 0, keepLast = false) {
  const signature = JSON.stringify([key, version]);
  const [result, setResult] = useState<{ key: string; signature: string; data?: T; error?: string }>();
  useEffect(() => {
    if (key === null) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void load(key, controller.signal).then(
        (data) => { if (!controller.signal.aborted) setResult({ key, signature, data }); },
        (error) => { if (!controller.signal.aborted) setResult({ key, signature, error: errorText(error) }); },
      );
    }, delay);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [key, signature, load, delay]);
  if (result?.signature === signature) return { ...result, pending: false };
  if (keepLast && result?.key === key && result.data !== undefined) return { ...result, pending: true };
  return undefined;
}

export function useTable<T>(encode: (query: DataTableQuery) => string | null, version: number, load: (key: string, signal: AbortSignal) =>
  Promise<{ items: T[]; total: number }>) {
  const [query, setQuery] = useState(initialQuery);
  const encoded = encode(query);
  const result = useRead(encoded, version, load, 160);
  const lastPage = result?.data ? Math.max(0, Math.ceil(result.data.total / query.pagination.pageSize) - 1) : null;
  const correcting = lastPage !== null && query.pagination.pageIndex > lastPage;
  if (correcting) setQuery({ ...query, pagination: { ...query.pagination, pageIndex: lastPage } });
  return {
    data: result?.data?.items ?? [], error: result?.error,
    loading: (encoded !== null && !result) || correcting,
    server: { query, onQueryChange: setQuery, rowCount: result?.data?.total ?? 0 },
  };
}

