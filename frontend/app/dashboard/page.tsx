import { cookies } from "next/headers";
import { LiveOverview } from "@/components/dashboard/live-overview";
import { DashboardShell } from "@/components/dashboard-shell";
import { ServiceStatus } from "@/components/service-status";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import { requireDashboardUser } from "@/lib/supabase/server";
import "./dashboard.css";

export const metadata = { title: "Overview", robots: { index: false, follow: false } };

export default async function Dashboard() {
  const user = await requireDashboardUser();
  const initialCollapsed = (await cookies()).get(sidebarPreferenceCookie)?.value === "collapsed";
  return (
    <DashboardShell email={user.email} initialCollapsed={initialCollapsed}>
      <LiveOverview key={user.id} />
      <ServiceStatus />
    </DashboardShell>
  );
}
