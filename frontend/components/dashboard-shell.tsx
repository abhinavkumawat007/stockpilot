"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import {
  Bell, Boxes, ChartColumn, ChartNoAxesCombined, ChevronRight, ClipboardList,
  Database, FlaskConical, LayoutDashboard, Lightbulb, LockKeyhole, Menu,
  PanelLeftClose, PanelLeftOpen, Settings, SlidersHorizontal, Truck,
} from "lucide-react";
import { AccountStatus } from "@/components/account-status";
import { Brand } from "@/components/brand";
import { ThemeSwitch } from "@/components/theme-switch";
import { IconButton } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";

const groups = [
  { name: "Workspace", modules: [
    ["Inventory", Boxes],
    ["Demand Forecasting", ChartNoAxesCombined],
    ["Sales Analytics", ChartColumn],
  ] },
  { name: "Intelligence", modules: [
    ["Smart Recommendations", Lightbulb],
    ["What-if Simulator", SlidersHorizontal],
    ["Model Lab", FlaskConical],
    ["Alerts", Bell],
  ] },
  { name: "Management", modules: [
    ["Suppliers", Truck],
    ["Purchase Orders", ClipboardList],
    ["Datasets", Database],
    ["Settings", Settings],
  ] },
] as const;

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <>
      <div className="sidebar-brand"><Brand /></div>
      <nav aria-label="Workspace navigation">
        {groups.map(({ name, modules }) => (
          <div key={name} className="nav-group">
            <h2 className="eyebrow">{name}</h2>
            {name === "Workspace" && (
              <Link
                href="/dashboard" className="nav-item active" aria-current="page"
                aria-label="Overview" title="Overview" onClick={onNavigate}
              >
                <LayoutDashboard size={17} /><span>Overview</span>
              </Link>
            )}
            {modules.map(([label, Icon]) => (
              <div key={label} className="nav-item future" title={`${label} (planned)`}>
                <Icon size={17} aria-hidden />
                <span>{label}<span className="sr-only"> (planned)</span></span>
                <LockKeyhole size={12} className="lock" aria-hidden />
              </div>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-note"><LockKeyhole size={13} /> Planned modules</div>
    </>
  );
}

export function DashboardShell({ email, children }: { email: string; children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className={`dashboard-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
      <a className="skip-link" href="#overview">Skip to overview</a>
      <aside id="sidebar" className="dashboard-sidebar">
        <Navigation />
      </aside>
      <div>
        <header className="dashboard-topbar">
          <div className="flex items-center gap-3">
            <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
              <SheetTrigger asChild>
                <IconButton className="mobile-menu" label="Open navigation">
                  <Menu size={20} />
                </IconButton>
              </SheetTrigger>
              <SheetContent side="left" className="navigation-sheet" title="Navigation" hideTitle closeLabel="Close navigation">
                <Navigation onNavigate={() => setMobileOpen(false)} />
              </SheetContent>
            </Sheet>
            <IconButton
              className="collapse-button"
              aria-controls="sidebar"
              aria-expanded={!collapsed}
              label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setCollapsed(!collapsed)}
            >
              {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
            </IconButton>
            <span className="breadcrumb">Workspace <ChevronRight size={13} /></span>
            <span>Overview</span>
          </div>
          <div className="flex items-center gap-4">
            <ThemeSwitch />
            <AccountStatus email={email} />
          </div>
        </header>
        <main id="overview" className="dashboard-content">{children}</main>
      </div>
    </div>
  );
}
