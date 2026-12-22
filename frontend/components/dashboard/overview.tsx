import { Fragment, type ReactNode } from "react";
import {
  Building2, CalendarDays,
  ListFilter, LockKeyhole,
} from "lucide-react";
import { Sparkline } from "@/components/charts/sparkline";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/feedback";
import {
  compactMetricFormat, compareMetricCounts, formatMetricCount, formatMetricDate,
  isMetricCount, overviewMetrics, type OverviewMetricKey, type OverviewMetrics,
} from "@/lib/dashboard-metrics";
import { MetricCard, PageHeader } from "./index";
import { DemandCard } from "./demand-card";
import { InventoryHealth, StockoutRisk } from "./inventory-panels";
import { InventoryActivity, ReplenishmentInsights } from "./operations-panels";
import "./overview.css";

const metricKeys = ["products", "stock", "low", "orders"] as const;
type OverviewProps = {
  context?: ReactNode;
  setup?: ReactNode;
  dateControl?: ReactNode;
  refreshControl?: ReactNode;
  values?: OverviewMetrics;
  stockCard?: ReactNode;
  metricNotes?: Partial<Record<OverviewMetricKey, string>>;
  healthPanel?: ReactNode;
  demandPanel?: ReactNode;
  riskPanel?: ReactNode;
  replenishmentPanel?: ReactNode;
  activityPanel?: ReactNode;
};

function OverviewMetricCard({ metricKey, values, note }: { metricKey: OverviewMetricKey; values?: OverviewMetrics; note?: string }) {
  const { title, unit, missing, definition } = overviewMetrics[metricKey];
  const metric = values?.[metricKey];
  const reading = metric?.status === "ready" ? metric : undefined;
  const value = reading?.current.value;
  const asOf = reading?.current.asOf ?? "";
  const abbreviated = isMetricCount(value) && value >= 100_000;
  const previous = reading?.previous;
  const priorDate = previous && previous.asOf < asOf ? formatMetricDate(previous.asOf) : null;
  const change = compareMetricCounts(value ?? null, priorDate ? previous?.value : null);
  const history = reading?.history?.flatMap(({ asOf: date, value: observation }) => {
    const label = formatMetricDate(date);
    return label && date <= asOf ? [{ label, value: isMetricCount(observation) ? observation : null }] : [];
  });
  const footer = change.kind === "percent" ? `vs ${priorDate}`
    : change.kind === "zero-baseline" ? `0 on ${priorDate}` : "No prior reading";

  return (
    <MetricCard title={title}
      definition={abbreviated ? `${definition} Current value is ${formatMetricCount(value)} ${unit}.` : definition}
      value={isMetricCount(value) ? value : null} animateValue
      numberFormat={abbreviated ? compactMetricFormat : undefined}
      valueLabel={isMetricCount(value) ? `${formatMetricCount(value)} ${value === 1 ? unit.slice(0, -1) : unit}` : undefined}
      comparison={note ?? footer}
      change={change.kind === "percent" ? change.percent : undefined}
      trend={change.kind === "percent" ? change.direction : undefined}
      trendTone={metricKey === "low" && change.kind === "percent" && change.direction === "up" ? "warning" : "neutral"}
      loading={metric?.status === "loading"}
      error={metric?.status === "error" ? "Couldn’t load metric" : undefined}
      missingLabel={note ?? missing}
      sparkline={history?.some(({ value }) => isMetricCount(value)) && (
        <Sparkline data={history} valueLabel={unit} summary={`${title} history`} showTable={false} />
      )} />
  );
}

function OverviewHeader({ context, dateControl, refreshControl }: Pick<OverviewProps, "context" | "dateControl" | "refreshControl">) {
  return (
    <PageHeader
      className="overview-header motion-rise"
      title="Inventory overview"
      description={
        <div className="overview-context">
          {context ?? <>
            <span><Building2 size={15} aria-hidden /> Workspace setup and imports are planned.</span>
            <StatusBadge>No data connected</StatusBadge>
          </>}
        </div>
      }
      actions={
        <>
          {dateControl ?? (
            <Button variant="secondary" disabled title="Date selection needs dated sales">
              <CalendarDays size={16} aria-hidden /> Date range <LockKeyhole size={12} aria-hidden />
            </Button>
          )}
          <Button variant="secondary" disabled title="Global filters need a supported reporting scope">
            <ListFilter size={16} aria-hidden /> Filters <LockKeyhole size={12} aria-hidden />
          </Button>
          {refreshControl}
        </>
      }
    />
  );
}

export function Overview({ setup, context, dateControl, refreshControl, values, stockCard, metricNotes, healthPanel, demandPanel, riskPanel, replenishmentPanel, activityPanel }: OverviewProps) {
  return (
    <div className="inventory-overview">
      <OverviewHeader context={context} dateControl={dateControl} refreshControl={refreshControl} />
      {setup}
      <div className="overview-metrics motion-stagger">
        {metricKeys.map((key) => <Fragment key={key}>{key === "stock" && stockCard
          ? stockCard : <OverviewMetricCard metricKey={key} values={values} note={metricNotes?.[key]} />}</Fragment>)}
      </div>
      <div className="overview-analysis motion-stagger">
        {demandPanel ?? <DemandCard />}
        {healthPanel ?? <InventoryHealth />}
        {riskPanel ?? <StockoutRisk />}
      </div>
      <div className="overview-operations motion-stagger">
        {replenishmentPanel ?? <ReplenishmentInsights />}
        {activityPanel ?? <InventoryActivity />}
      </div>
    </div>
  );
}
