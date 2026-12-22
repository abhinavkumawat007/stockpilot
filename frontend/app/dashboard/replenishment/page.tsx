import { cookies } from "next/headers";
import { DashboardShell } from "@/components/dashboard-shell";
import { ReplenishmentWorkspace } from "@/components/replenishment/workspace";
import { requireDashboardEmail } from "@/lib/supabase/server";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import "../dashboard.css";
import "../inventory/inventory.css";
import "../sales/sales.css";
import "./replenishment.css";

export const metadata = { title: "Replenishment Intelligence", robots: { index: false, follow: false } };

export default async function ReplenishmentPage({ searchParams }: {
  searchParams: Promise<{ product_id?: string | string[] }>;
}) {
  const email = await requireDashboardEmail();
  const preference = (await cookies()).get(sidebarPreferenceCookie)?.value;
  const { product_id: id } = await searchParams;
  const product = Array.isArray(id) ? "" : id;
  return <DashboardShell current="Replenishment" email={email} initialCollapsed={preference === "collapsed"}>
    <ReplenishmentWorkspace key={product} initialId={product} />
  </DashboardShell>;
}
