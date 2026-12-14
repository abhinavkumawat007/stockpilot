import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { SectionHeader } from "./headers";
import { EmptyState, ErrorState } from "./states";

type ChartCardProps = {
  title: string;
  className?: string;
  description?: ReactNode;
  actions?: ReactNode;
  filters?: ReactNode;
  children?: ReactNode;
  loading?: boolean;
  empty?: boolean;
  emptyState?: ReactNode;
  error?: string;
  onRetry?: () => void;
};

export function ChartCard({
  title, className, description, actions, filters, children, loading, empty, emptyState, error, onRetry,
}: ChartCardProps) {
  let content = children;
  if (loading) {
    content = (
      <div role="status">
        <span className="sr-only">Loading {title}</span>
        <Skeleton className="chart-placeholder" />
      </div>
    );
  } else if (error) {
    content = (
      <ErrorState
        title="Unable to load chart"
        description={error}
        action={onRetry && <Button type="button" variant="secondary" onClick={onRetry}>Try again</Button>}
      />
    );
  } else if (empty || children == null || children === false) {
    content = emptyState ?? <EmptyState />;
  }

  return (
    <Card className={className ? `chart-card ${className}` : "chart-card"} aria-label={title} aria-busy={loading}>
      <CardHeader>
        <SectionHeader title={title} description={description} actions={actions} />
        {filters && <div className="chart-filters">{filters}</div>}
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
