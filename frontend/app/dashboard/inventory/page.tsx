import { cookies } from "next/headers";
import { DashboardShell } from "@/components/dashboard-shell";
import { InventoryWorkspace } from "@/components/inventory/workspace";
import { requireDashboardEmail } from "@/lib/supabase/server";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import "../dashboard.css";
import "./inventory.css";

export const metadata = { title: "Inventory", robots: { index: false, follow: false } };

export default async function InventoryPage({ searchParams }: { searchParams: Promise<{ tab?: string }> }) {
  const email = await requireDashboardEmail();
  const preference = (await cookies()).get(sidebarPreferenceCookie)?.value;
  return <DashboardShell current="Inventory" email={email} initialCollapsed={preference === "collapsed"}>
    <InventoryWorkspace initialTab={(await searchParams).tab === "history" ? "history" : "products"} />
  </DashboardShell>;
}
