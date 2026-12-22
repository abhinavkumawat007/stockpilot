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
        <EmptyState icon={<DemandIllustration />} title="Forecasts by product"
          description="Select an active product in Demand Forecasting to check its last 28 days of verified sales." />
      }>
      {children}
    </ChartCard>
  );
}
