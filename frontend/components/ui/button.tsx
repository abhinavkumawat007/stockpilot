import { LoaderCircle } from "lucide-react";
import type { ComponentProps } from "react";

type Variant = "primary" | "secondary" | "outline" | "ghost" | "destructive";
type ButtonProps = ComponentProps<"button"> & { variant?: Variant; loading?: boolean };

// Links keep their native navigation semantics while sharing the button styles.
export function buttonClassName(variant: Variant = "primary", extra = "") {
  return `button button-${variant} ${extra}`.trim();
}

export function Button({
  variant, className, type = "button", loading, disabled, children, ...props
}: ButtonProps) {
  return (
    <button
      data-slot="button"
      type={type}
      className={buttonClassName(variant, className)}
      disabled={disabled || loading}
      aria-busy={loading}
      {...props}
    >
      {loading && <LoaderCircle size={16} className="animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

export function IconButton({
  label, className = "", variant = "ghost", children, loading, ...props
}: Omit<ButtonProps, "aria-label"> & { label: string }) {
  return (
    <Button
      {...props}
      variant={variant}
      className={`icon-button ${className}`}
      aria-label={label}
      loading={loading}
    >
      {!loading && children}
    </Button>
  );
}
