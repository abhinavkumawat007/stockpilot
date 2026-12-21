import { cookies } from "next/headers";
import { DashboardShell } from "@/components/dashboard-shell";
import { ForecastWorkspace } from "@/components/sales/forecast-workspace";
import { requireDashboardEmail } from "@/lib/supabase/server";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import "../dashboard.css";
import "../inventory/inventory.css";
import "../sales/sales.css";
import "./forecasts.css";

export const metadata = { title: "Demand Forecasting", robots: { index: false, follow: false } };

export default async function SalesPage() {
  const email = await requireDashboardEmail();
  const preference = (await cookies()).get(sidebarPreferenceCookie)?.value;
  return <DashboardShell current="Demand Forecasting" email={email} initialCollapsed={preference === "collapsed"}>
    <ForecastWorkspace />
  </DashboardShell>;
}
