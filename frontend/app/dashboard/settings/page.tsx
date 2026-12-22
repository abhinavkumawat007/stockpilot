import { cookies } from "next/headers";
import { KeyRound, Monitor, UserRound, Building2 } from "lucide-react";
import { forgotPassword } from "@/app/auth/actions";
import { SignOutForm } from "@/components/account-status";
import { PageHeader } from "@/components/dashboard";
import { DashboardShell } from "@/components/dashboard-shell";
import { ThemeSwitch } from "@/components/theme-switch";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";
import { requireDashboardEmail, requireDashboardUser } from "@/lib/supabase/server";
import { ResetLink, WorkspaceInfo } from "./controls";
import "../dashboard.css";

export const metadata = { title: "Settings", robots: { index: false, follow: false } };

export default async function SettingsPage() {
  const { id, email } = await requireDashboardUser();
  const collapsed = (await cookies()).get(sidebarPreferenceCookie)?.value === "collapsed";

  async function requestReset() {
    "use server";
    const form = new FormData();
    form.set("email", await requireDashboardEmail());
    return forgotPassword({}, form);
  }

  return <DashboardShell current="Settings" email={email} initialCollapsed={collapsed}>
    <div className="grid max-w-3xl gap-5">
      <PageHeader title="Settings" description="Manage your account and how StockPilot looks on this device." />
      <div className="panel divide-y divide-border px-4 sm:px-6">
        <section className="settings-row">
          <div><h2><UserRound aria-hidden />Account</h2><p>{email}</p></div>
          <SignOutForm />
        </section>
        <section className="settings-row">
          <div><h2><Monitor aria-hidden />Appearance</h2><p>Light, dark or system. Saved in this browser.</p></div>
          <ThemeSwitch name="settings-appearance" />
        </section>
        <section className="settings-row">
          <div><h2><KeyRound aria-hidden />Password</h2><p>Send a reset link to your verified email address.</p></div>
          <ResetLink action={requestReset} />
        </section>
        <section className="settings-row">
          <div><h2><Building2 aria-hidden />Workspace</h2><WorkspaceInfo key={id} /></div>
        </section>
      </div>
    </div>
  </DashboardShell>;
}
