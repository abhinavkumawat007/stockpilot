import type { ComponentProps, ReactNode } from "react";
import { CircleAlert, CircleCheck, Info, TriangleAlert } from "lucide-react";

const icons = { neutral: Info, success: CircleCheck, warning: TriangleAlert, danger: CircleAlert, info: Info };
export type Tone = keyof typeof icons;

export function StatusBadge({
  tone = "neutral", className = "", ...props
}: ComponentProps<"span"> & { tone?: Tone }) {
  return <span data-tone={tone} className={`status-badge ${className}`} {...props} />;
}

export function Alert({
  tone = "info", className = "", icon, children, ...props
}: ComponentProps<"div"> & { tone?: Tone; icon?: ReactNode }) {
  const Icon = icons[tone];
  return (
    <div role={tone === "danger" ? "alert" : "status"} data-tone={tone} className={`ui-alert ${className}`} {...props}>
      <span aria-hidden>{icon ?? <Icon size={17} />}</span>
      <div>{children}</div>
    </div>
  );
}

export function Progress({ label, value, className = "", ...props }: ComponentProps<"progress"> & { label: string }) {
  return <progress className={`ui-progress ${className}`} aria-label={label} max={100} value={value} {...props} />;
}
