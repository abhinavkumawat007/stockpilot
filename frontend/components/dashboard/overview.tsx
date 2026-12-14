import type { ReactNode } from "react";
import {
  ArrowLeftRight, Boxes, Building2, CalendarDays, ChartNoAxesCombined, ClipboardList,
  ListFilter, LockKeyhole, PackageCheck, PackageMinus, PackageOpen, Radar,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/feedback";
import { ChartCard, EmptyState, MetricCard, PageHeader } from "./index";
import { DemandIllustration } from "./demand-illustration";
import "./overview.css";

const metrics = [
  { key: "products", title: "Products", Icon: Boxes, missing: "Product catalog needed" },
  { key: "stock", title: "Stock on hand", Icon: PackageOpen, missing: "Inventory counts needed" },
  { key: "low", title: "Low stock", Icon: PackageMinus, missing: "Stock thresholds needed" },
  { key: "orders", title: "Open orders", Icon: ClipboardList, missing: "Purchase orders needed" },
] as const;

type Metric = { value: number; comparison: string; change?: number };
type StockLevels = { healthy: number; low: number; out: number };
type OverviewProps = {
  context?: ReactNode;
  dateControl?: ReactNode;
  values?: Partial<Record<typeof metrics[number]["key"], Metric>>;
  levels?: StockLevels;
  demand?: ReactNode;
  risk?: ReactNode;
  replenishment?: ReactNode;
  activity?: ReactNode;
};

function OverviewHeader({ context, dateControl }: Pick<OverviewProps, "context" | "dateControl">) {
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
          <Button variant="secondary" disabled title="Workspace filters are planned">
            <ListFilter size={16} aria-hidden /> Filters <LockKeyhole size={12} aria-hidden />
          </Button>
        </>
      }
    />
  );
}

const count = new Intl.NumberFormat("en-US");
const bands = [
  { key: "healthy", label: "Healthy" },
  { key: "low", label: "Low stock" },
  { key: "out", label: "Out of stock" },
] as const;

function InventoryHealth({ levels }: { levels?: StockLevels }) {
  return (
    <ChartCard className="overview-health" title="Inventory health"
      description={levels ? "Products by stock level" : "Requires counts and stock thresholds."}>
      <div className="health-track" aria-hidden>
        {levels && bands.map(({ key }) => (
          <span key={key} data-band={key} style={{ flexGrow: levels[key] }} />
        ))}
      </div>
      <dl className="health-legend">
        {bands.map(({ key, label }) => (
          <div key={key}>
            <dt><span data-band={key} />{label}</dt>
            <dd>
              {levels ? count.format(levels[key]) : <><span aria-hidden>—</span><span className="sr-only">No data</span></>}
            </dd>
          </div>
        ))}
      </dl>
    </ChartCard>
  );
}

// The protected route supplies no business data. Each slot can be populated independently.
export function Overview({ context, dateControl, values, levels, demand, risk, replenishment, activity }: OverviewProps) {
  return (
    <div className="inventory-overview">
      <OverviewHeader context={context} dateControl={dateControl} />
      <div className="overview-metrics motion-stagger">
        {metrics.map(({ key, title, Icon, missing }) => {
          const metric = values?.[key];
          return (
            <MetricCard key={key} title={title} icon={<Icon size={17} />}
              value={metric && Number.isFinite(metric.value) ? count.format(metric.value) : null} comparison={metric?.comparison}
              change={metric?.change} missingLabel={missing} />
          );
        })}
      </div>
      <div className="overview-analysis motion-stagger">
        <ChartCard className="overview-demand" title="Demand intelligence"
          actions={<ChartNoAxesCombined size={19} aria-hidden />}
          description={demand ? "Daily unit sales" : "Daily sales and forecasts"}
          emptyState={
            <EmptyState icon={<DemandIllustration />} title="No forecast yet"
              description="Forecasts need dated sales for each product and a validated model." />
          }>
          {demand}
        </ChartCard>
        <InventoryHealth levels={levels} />
        <ChartCard className="overview-risk" title="Stockout risk"
          emptyState={
            <EmptyState icon={<Radar size={36} strokeWidth={1.3} />} title="Risk not assessed"
              description="Sales history, stock counts and supplier lead times are needed." />
          }>
          {risk}
        </ChartCard>
      </div>
      <div className="overview-operations motion-stagger">
        <ChartCard title="Replenishment insights"
          emptyState={
            <EmptyState icon={<PackageCheck size={23} />} title="No suggestions yet"
              description="Order planning requires a forecast, incoming orders and supplier terms." />
          }>
          {replenishment}
        </ChartCard>
        <ChartCard title="Recent inventory activity"
          emptyState={
            <EmptyState icon={<ArrowLeftRight size={22} />} title="No movement history"
              description="Receipts, shipments and stock adjustments will appear here once recorded." />
          }>
          {activity}
        </ChartCard>
      </div>
    </div>
  );
}
