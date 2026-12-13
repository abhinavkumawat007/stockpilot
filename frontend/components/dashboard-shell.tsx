"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import {
  Bell, Boxes, ChartColumn, ChartNoAxesCombined, ChevronRight, ClipboardList,
  Database, FlaskConical, LayoutDashboard, Lightbulb, LockKeyhole, Menu,
  PanelLeftClose, PanelLeftOpen, Search, Settings, SlidersHorizontal, Truck,
} from "lucide-react";
import { AccountStatus } from "@/components/account-status";
import { Brand } from "@/components/brand";
import { ThemeSwitch } from "@/components/theme-switch";
import { CommandPalette, type CommandDestination } from "@/components/ui/interactive/command-palette";
import { IconButton } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { Tooltip } from "@/components/ui/tooltip";
import { sidebarPreferenceCookie } from "@/lib/sidebar-preference";

const desktopQuery = "(width > 980px)";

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

const destinations: CommandDestination[] = [
  { label: "Overview", href: "/dashboard", keywords: "dashboard workspace" },
  { label: "StockPilot home", href: "/", keywords: "landing" },
  ...groups.flatMap(({ modules }) => modules.map(([label]) => ({ label, planned: true as const }))),
];

function Navigation({ collapsed = false, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const overview = (
    <Link href="/dashboard" className="nav-item active" aria-current="page" onNavigate={onNavigate}>
      <LayoutDashboard size={18} aria-hidden />
      <span className="nav-label">Overview</span>
    </Link>
  );

  return (
    <>
      <div className="sidebar-brand"><Brand /></div>
      <nav className="sidebar-nav" aria-label="Workspace navigation">
        {groups.map(({ name, modules }) => (
          <div key={name} className="nav-group">
            <h2 className="eyebrow">{name}</h2>
            <ul>
              {name === "Workspace" && (
                <li>{collapsed ? <Tooltip side="right" content="Overview">{overview}</Tooltip> : overview}</li>
              )}
              {modules.map(([label, Icon]) => {
                const item = (
                  <span className="nav-item future">
                    <Icon size={18} aria-hidden />
                    <span className="nav-label">{label}<span className="sr-only"> (planned)</span></span>
                    <LockKeyhole size={12} className="lock" aria-hidden />
                  </span>
                );
                return (
                  <li key={label}>
                    {collapsed ? <Tooltip side="right" content={label + " (planned)"}>{item}</Tooltip> : item}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>
      <div className="sidebar-note"><LockKeyhole size={13} aria-hidden /> <span className="nav-label">Planned modules</span></div>
    </>
  );
}

export function DashboardShell({ email, initialCollapsed, children }: {
  email: string;
  initialCollapsed: boolean;
  children: ReactNode;
}) {
  const [collapsed, setCollapsed] = useState(initialCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);
  const collapseButton = useRef<HTMLButtonElement>(null);
  const overview = useRef<HTMLElement>(null);
  const navigatedFromDrawer = useRef(false);

  useEffect(() => {
    const desktop = window.matchMedia(desktopQuery);
    function closeOnDesktop(event: MediaQueryListEvent) {
      if (event.matches) setMobileOpen(false);
    }
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, []);

  function toggleSidebar() {
    const next = !collapsed;
    setCollapsed(next);
    const secure = window.location.protocol === "https:" ? "; Secure" : "";
    document.cookie = sidebarPreferenceCookie + "=" + (next ? "collapsed" : "expanded") +
      "; Max-Age=31536000; Path=/dashboard; SameSite=Lax" + secure;
  }

  return (
    <div className={collapsed ? "dashboard-shell sidebar-collapsed" : "dashboard-shell"}>
      <a className="skip-link" href="#overview">Skip to overview</a>
      <aside id="sidebar" className="dashboard-sidebar">
        <Navigation collapsed={collapsed} />
      </aside>
      <div>
        <header className="dashboard-topbar">
          <div className="topbar-location">
            <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
              <SheetTrigger asChild>
                <IconButton className="mobile-menu" label="Open navigation">
                  <Menu size={20} aria-hidden />
                </IconButton>
              </SheetTrigger>
              <SheetContent
                side="left" className="navigation-sheet" title="Navigation" hideTitle closeLabel="Close navigation"
                onCloseAutoFocus={(event) => {
                  const target = navigatedFromDrawer.current ? overview.current :
                    window.matchMedia(desktopQuery).matches ? collapseButton.current : null;
                  navigatedFromDrawer.current = false;
                  if (target) {
                    event.preventDefault();
                    target.focus({ preventScroll: true });
                  }
                }}
              >
                <Navigation onNavigate={() => {
                  navigatedFromDrawer.current = true;
                  setMobileOpen(false);
                }} />
              </SheetContent>
            </Sheet>
            <IconButton
              ref={collapseButton}
              className="collapse-button"
              aria-controls="sidebar"
              aria-expanded={!collapsed}
              label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={toggleSidebar}
            >
              {collapsed ? <PanelLeftOpen size={18} aria-hidden /> : <PanelLeftClose size={18} aria-hidden />}
            </IconButton>
            <nav aria-label="Breadcrumb">
              <ol className="breadcrumb">
                <li className="breadcrumb-parent">Workspace <ChevronRight size={12} aria-hidden /></li>
                <li aria-current="page">Overview</li>
              </ol>
            </nav>
          </div>
          <div className="topbar-actions">
            <CommandPalette destinations={destinations} shortcut={!mobileOpen} trigger={
              <IconButton label="Open command palette" title="Open command palette (Ctrl or Command + K)"
                aria-keyshortcuts="Control+K Meta+K">
                <Search size={18} aria-hidden />
              </IconButton>
            } />
            <ThemeSwitch />
            <AccountStatus email={email} />
          </div>
        </header>
        <main ref={overview} id="overview" tabIndex={-1} className="dashboard-content">{children}</main>
      </div>
    </div>
  );
}
