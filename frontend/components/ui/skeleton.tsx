import type { ComponentProps } from "react";

export function Skeleton({ className = "", ...props }: ComponentProps<"span">) {
  return <span {...props} aria-hidden className={`skeleton ${className}`} />;
}
