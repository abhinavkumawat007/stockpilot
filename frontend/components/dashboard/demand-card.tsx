import type { ReactNode } from "react";
import { ChartNoAxesCombined } from "lucide-react";
import type { DemandStatus } from "@/lib/demand-analytics";
import { ChartCard } from "./chart-card";
import { DemandIllustration } from "./demand-illustration";
import { EmptyState } from "./states";

export function DemandCard({ status = "unavailable", filters, children }: {
  status?: DemandStatus;
  filters?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <ChartCard className="overview-demand" title="Demand intelligence"
      actions={<ChartNoAxesCombined size={19} aria-hidden />}
      description="Daily sales and forecasts"
      filters={filters}
      loading={status === "loading"}
      error={status === "error" ? "The sales and forecast data could not be loaded." : undefined}
      empty={status === "unavailable"}
      emptyState={
        <EmptyState icon={<DemandIllustration />} title="No forecast yet"
          description="Daily sales need dated product records. Forecasts also need a validated model." />
      }>
      {children}
    </ChartCard>
  );
}
