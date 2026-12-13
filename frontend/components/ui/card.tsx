import type { ComponentProps } from "react";

export function Card({ className = "", ...props }: ComponentProps<"article">) {
  return <article className={`panel ${className}`} {...props} />;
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
