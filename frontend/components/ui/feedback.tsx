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

export function Progress({ label, value, max = 100, className = "", ...props }: ComponentProps<"progress"> & { label: string }) {
  const limit = Number(max) > 0 ? Number(max) : 1;
  const fraction = value == null ? 1 : Math.min(1, Math.max(0, Number(value) / limit || 0));
  return (
    <span className="progress-track">
      <progress className={`ui-progress ${className}`} aria-label={label} max={max} value={value} {...props} />
      <span className="progress-fill" aria-hidden style={{ transform: `scaleX(${fraction})` }} />
    </span>
  );
}
