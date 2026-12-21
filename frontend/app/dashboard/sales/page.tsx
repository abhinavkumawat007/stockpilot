import { cookies } from "next/headers";
import { DashboardShell } from "@/components/dashboard-shell";
import { SalesWorkspace } from "@/components/sales/workspace";
import { requireDashboardEmail } from "@/lib/supabase/server";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import "../dashboard.css";
import "../inventory/inventory.css";
import "./sales.css";

export const metadata = { title: "Sales History", robots: { index: false, follow: false } };

export default async function SalesPage() {
  const email = await requireDashboardEmail();
  const preference = (await cookies()).get(sidebarPreferenceCookie)?.value;
  return <DashboardShell current="Sales History" email={email} initialCollapsed={preference === "collapsed"}>
    <SalesWorkspace />
  </DashboardShell>;
}
