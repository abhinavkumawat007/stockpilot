import type { ReactNode } from "react";
import { Info, Minus, TrendingDown, TrendingUp } from "lucide-react";
import { AnimatedNumber } from "@/components/animations/animated-number";
import { Card, CardContent, CardFooter, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { IconButton } from "@/components/ui/button";
import { Tooltip } from "@/components/ui/tooltip";
import { formatMetricPercent, type MetricDirection } from "@/lib/dashboard-metrics";

type MetricCardProps = {
  title: string;
  heading?: "h2" | "h3";
  value?: string | number | null;
  animateValue?: boolean;
  numberFormat?: Intl.NumberFormatOptions;
  valueLabel?: string;
  icon?: ReactNode;
  definition?: string;
  change?: number;
  comparison?: ReactNode;
  trend?: MetricDirection;
  trendTone?: "neutral" | "positive" | "warning" | "negative";
  sparkline?: ReactNode;
  loading?: boolean;
  missingLabel?: string;
  error?: string;
};

const trends = { up: TrendingUp, down: TrendingDown, flat: Minus };

function Change({ change, trend, trendTone = "neutral" }: Pick<MetricCardProps, "change" | "trend" | "trendTone">) {
  const amount = Number.isFinite(change) ? change : undefined;
  if (amount === undefined && !trend) return null;
  const direction = trend ?? (!amount ? "flat" : amount > 0 ? "up" : "down");
  const Icon = trends[direction];
  return (
    <span className="metric-change" data-trend={direction} data-trend-tone={trendTone}>
      <Icon aria-hidden size={14} />
      <span className="sr-only">Trend {direction} </span>
      {amount !== undefined && <>
        <span className="sr-only">{formatMetricPercent(amount)}</span>
        <span aria-hidden>{formatMetricPercent(amount, true)}</span>
      </>}
    </span>
  );
}

function MetricIcon({ title, definition, icon }: Pick<MetricCardProps, "title" | "definition" | "icon">) {
  if (!definition) return icon && <span className="metric-icon" aria-hidden>{icon}</span>;
  return (
    <Tooltip content={definition} openOnPress>
      <IconButton className="metric-definition" label={`About ${title}`}>
        <Info size={15} aria-hidden />
      </IconButton>
    </Tooltip>
  );
}

export function MetricCardSkeleton({ title, heading: Heading = "h2", icon, definition }: {
  title?: string;
} & Pick<MetricCardProps, "heading" | "icon" | "definition">) {
  return (
    <Card className="metric-card" aria-label={title} aria-busy="true" data-state="loading">
      <CardHeader>
        {title ? <Heading>{title}</Heading> : <Skeleton className="metric-label-placeholder" />}
        {title && <MetricIcon title={title} icon={icon} definition={definition} />}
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
  title, heading: Heading = "h2", value, animateValue, numberFormat, valueLabel, icon, definition,
  change, comparison, trend, trendTone, sparkline, loading, error, missingLabel = "No data available",
}: MetricCardProps) {
  if (loading) return <MetricCardSkeleton title={title} heading={Heading} icon={icon} definition={definition} />;
  const missing = !!error || (typeof value === "string" ? !value.trim() : !Number.isFinite(value));
  const display = animateValue && typeof value === "number" ? <AnimatedNumber value={value} format={numberFormat} /> : value;

  return (
    <Card className="metric-card" aria-label={title} data-missing={missing}
      data-state={error ? "error" : missing ? "unavailable" : "ready"}>
      <CardHeader>
        <Heading>{title}</Heading>
        <MetricIcon title={title} definition={definition} icon={icon} />
      </CardHeader>
      <CardContent>
        <div className="metric">
          {missing ? <><span aria-hidden>—</span><span className="sr-only">{error ? "Unavailable" : "No data"}</span></>
            : valueLabel ? <><span aria-hidden>{display}</span><span className="sr-only">{valueLabel}</span></> : display}
        </div>
        {!missing && <Change change={change} trend={trend} trendTone={trendTone} />}
        {!missing && sparkline && <div className="metric-sparkline">{sparkline}</div>}
      </CardContent>
      {(missing || comparison != null) && <CardFooter>{error ?? (missing ? missingLabel : comparison)}</CardFooter>}
    </Card>
  );
}
