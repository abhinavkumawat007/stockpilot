import { cookies } from "next/headers";
import type { ReactNode } from "react";
import { DashboardShell } from "@/components/dashboard-shell";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import { requireDashboardEmail } from "@/lib/supabase/server";

export async function PurchasingPage({ title, children }: { title: "Suppliers" | "Purchase Orders"; children: ReactNode }) {
  const email = await requireDashboardEmail();
  const preference = (await cookies()).get(sidebarPreferenceCookie)?.value;
  return <DashboardShell current={title} email={email} initialCollapsed={preference === "collapsed"}>
    {children}
  </DashboardShell>;
}
