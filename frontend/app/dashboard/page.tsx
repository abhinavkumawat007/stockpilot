import { Boxes, ChartNoAxesCombined, ClipboardList, PackageOpen } from "lucide-react";
import { cookies } from "next/headers";
import { ChartCard, EmptyState, MetricCard, PageHeader } from "@/components/dashboard";
import { DashboardShell } from "@/components/dashboard-shell";
import { ServiceStatus } from "@/components/service-status";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import { requireDashboardEmail } from "@/lib/supabase/server";
import "./dashboard.css";

export const metadata = { title: "Overview", robots: { index: false, follow: false } };

const sections = [
  { name: "Products", Icon: Boxes, missing: "Product catalog" },
  { name: "Stock on hand", Icon: PackageOpen, missing: "Inventory counts" },
  { name: "Open orders", Icon: ClipboardList, missing: "Purchase orders" },
];

export default async function Dashboard() {
  const email = await requireDashboardEmail();
  const initialCollapsed = (await cookies()).get(sidebarPreferenceCookie)?.value === "collapsed";
  return (
    <DashboardShell email={email} initialCollapsed={initialCollapsed}>
      <PageHeader
        className="welcome motion-rise"
        title="Inventory overview"
        description="No data sources are connected. Dataset imports are coming in a later release."
      />
      <div className="summary-grid motion-stagger">
        {sections.map(({ name, Icon, missing }) => (
          <MetricCard key={name} title={name} icon={<Icon size={18} />} missingLabel={`${missing} needed`} />
        ))}
      </div>
      <div className="dashboard-grid motion-stagger">
        <ChartCard
          title="Demand forecast"
          emptyState={
            <EmptyState
              icon={<ChartNoAxesCombined size={32} />}
              title="No forecast yet"
              description="Forecasts need historical sales by product and date, followed by model validation."
            />
          }
        />
        <ServiceStatus />
      </div>
    </DashboardShell>
  );
}
