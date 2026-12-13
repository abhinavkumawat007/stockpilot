import { LoaderCircle } from "lucide-react";

export default function Loading() {
  return (
    <div role="status" className="flex min-h-svh items-center justify-center gap-3">
      <LoaderCircle className="animate-spin" size={19} /> Checking your session…
    </div>
  );
}
