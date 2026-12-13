import type { ComponentProps } from "react";

export function Card({ className = "", interactive, ...props }: ComponentProps<"article"> & { interactive?: boolean }) {
  return <article data-interactive={interactive || undefined} className={`panel ${className}`} {...props} />;
}

export function CardHeader({ className = "", ...props }: ComponentProps<"div">) {
  return <div className={`card-header ${className}`} {...props} />;
}

export function CardContent({ className = "", ...props }: ComponentProps<"div">) {
  return <div className={`card-content ${className}`} {...props} />;
}

export function CardFooter({ className = "", ...props }: ComponentProps<"div">) {
  return <div className={`card-footer ${className}`} {...props} />;
}
