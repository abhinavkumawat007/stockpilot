import type { ComponentProps } from "react";

type CheckProps = Omit<ComponentProps<"input">, "type" | "role"> & { label: string };

export function Checkbox({ label, ...props }: CheckProps) {
  return (
    <label className="choice">
      <input type="checkbox" {...props} />
      {label}
    </label>
  );
}

export function Switch({ label, ...props }: CheckProps) {
  return (
    <label className="choice">
      <input type="checkbox" role="switch" {...props} />
      {label}
    </label>
  );
}
