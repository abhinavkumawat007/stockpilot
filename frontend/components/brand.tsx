import Link from "next/link";

export function Brand({ prefetch }: { prefetch?: boolean } = {}) {
  return (
    <Link href="/" prefetch={prefetch} className="brand" aria-label="StockPilot home">
      <svg aria-hidden="true" width="32" height="32" viewBox="0 0 36 36" fill="currentColor">
        <path fill="var(--amber)" d="M18 1 35 10 18 19 1 10Z" />
        <path d="m1 14 17 9 17-9v6l-17 9-17-9z" />
        <path fill="var(--ember)" d="m1 23 17 9 17-9v5l-17 8-17-8z" />
      </svg>
      <span>StockPilot</span>
    </Link>
  );
}
