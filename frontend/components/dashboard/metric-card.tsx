import type { ReactNode } from "react";
import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import { AnimatedNumber } from "@/components/animations/animated-number";
import { Card, CardContent, CardFooter, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

type MetricCardProps = {
  title: string;
  heading?: "h2" | "h3";
  value?: string | number | null;
  animateValue?: boolean;
  icon?: ReactNode;
  change?: number;
  comparison?: ReactNode;
  trend?: "up" | "down" | "flat";
  sparkline?: ReactNode;
  loading?: boolean;
  missingLabel?: string;
};

const percentage = new Intl.NumberFormat("en-US", { signDisplay: "exceptZero", maximumFractionDigits: 2 });
const trends = { up: TrendingUp, down: TrendingDown, flat: Minus };

function Change({ change, trend }: Pick<MetricCardProps, "change" | "trend">) {
  const amount = Number.isFinite(change) ? change : undefined;
  if (amount === undefined && !trend) return null;
  const direction = trend ?? (!amount ? "flat" : amount > 0 ? "up" : "down");
  const Icon = trends[direction];
  return (
    <span className="metric-change" data-trend={direction}>
      <Icon aria-hidden size={15} />
      <span className="sr-only">Trend {direction} </span>
      {amount !== undefined && `${percentage.format(amount)}%`}
    </span>
  );
}

export function MetricCardSkeleton({ title, heading: Heading = "h2" }: { title?: string; heading?: MetricCardProps["heading"] }) {
  return (
    <Card className="metric-card" aria-label={title} aria-busy="true">
      <CardHeader>
        {title ? <Heading>{title}</Heading> : <Skeleton className="metric-label-placeholder" />}
      </CardHeader>
      <CardContent role="status">
        <span className="sr-only">Loading {title ?? "metric"}</span>
        <Skeleton className="metric-value-placeholder" />
      </CardContent>
      <CardFooter><Skeleton className="metric-label-placeholder" /></CardFooter>
    </Card>
  );
}

export function MetricCard({
  title, heading: Heading = "h2", value, animateValue, icon, change, comparison, trend, sparkline, loading, missingLabel = "No data available",
}: MetricCardProps) {
  if (loading) return <MetricCardSkeleton title={title} heading={Heading} />;
  const missing = typeof value === "string" ? !value.trim() : !Number.isFinite(value);

  return (
    <Card className="metric-card" aria-label={title} data-missing={missing}>
      <CardHeader>
        <Heading>{title}</Heading>
        {icon && <span className="metric-icon" aria-hidden>{icon}</span>}
      </CardHeader>
      <CardContent>
        <div className="metric">
          {missing ? <><span aria-hidden>—</span><span className="sr-only">No data</span></>
            : animateValue && typeof value === "number" ? <AnimatedNumber value={value} /> : value}
        </div>
        {!missing && <Change change={change} trend={trend} />}
        {!missing && sparkline && <div className="metric-sparkline">{sparkline}</div>}
      </CardContent>
      {(missing || comparison != null) && <CardFooter>{missing ? missingLabel : comparison}</CardFooter>}
    </Card>
  );
}
