import { Skeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <div role="status" className="grid min-h-svh content-center justify-items-center gap-3 text-description">
      Checking your session…
      <Skeleton className="w-44" style={{ height: 4 }} />
    </div>
  );
}
