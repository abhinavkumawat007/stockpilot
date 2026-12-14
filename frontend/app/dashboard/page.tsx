import { cookies } from "next/headers";
import { Overview } from "@/components/dashboard/overview";
import { DashboardShell } from "@/components/dashboard-shell";
import { ServiceStatus } from "@/components/service-status";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import { requireDashboardEmail } from "@/lib/supabase/server";
import "./dashboard.css";

export const metadata = { title: "Overview", robots: { index: false, follow: false } };

export default async function Dashboard() {
  const email = await requireDashboardEmail();
  const initialCollapsed = (await cookies()).get(sidebarPreferenceCookie)?.value === "collapsed";
  return (
    <DashboardShell email={email} initialCollapsed={initialCollapsed}>
      <Overview />
      <ServiceStatus />
    </DashboardShell>
  );
}
