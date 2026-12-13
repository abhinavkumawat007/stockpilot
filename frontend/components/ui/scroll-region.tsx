"use client";

import type { ReactNode } from "react";

export function ScrollRegion({ label, className, children }: {
  label: string;
  className: string;
  children: ReactNode;
}) {
  return (
    <div className={className} tabIndex={0} role="region" aria-label={label} onKeyDown={(event) => {
      if (event.target !== event.currentTarget || event.ctrlKey || event.metaKey || event.altKey) return;
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      const region = event.currentTarget;
      if (region.scrollWidth <= region.clientWidth) return;
      event.preventDefault();
      region.scrollLeft += event.key === "ArrowRight" ? 48 : -48;
    }}>
      {children}
    </div>
  );
}
