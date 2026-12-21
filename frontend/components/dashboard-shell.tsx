"use client";

import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import Link from "next/link";
import {
  Bell, Boxes, ChartColumn, ChartNoAxesCombined, ChevronRight, ClipboardList,
  Database, FlaskConical, LayoutDashboard, Lightbulb, LockKeyhole, Menu,
  PanelLeftClose, PanelLeftOpen, ReceiptText, Search, Settings, SlidersHorizontal, Truck,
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
    ["Sales Analytics", ChartColumn],
  ] },
  { name: "Intelligence", modules: [
    ["Smart Recommendations", Lightbulb],
    ["What-if Simulator", SlidersHorizontal],
    ["Model Lab", FlaskConical],
    ["Alerts", Bell],
  ] },
  { name: "Management", modules: [
    ["Datasets", Database],
    ["Settings", Settings],
  ] },
] as const;

const implemented = [
  { label: "Overview", href: "/dashboard", keywords: "dashboard workspace", group: "Workspace", Icon: LayoutDashboard },
  { label: "Inventory", href: "/dashboard/inventory", keywords: "products categories stock", group: "Workspace", Icon: Boxes },
  { label: "Sales History", href: "/dashboard/sales", keywords: "daily sales CSV import readiness", group: "Workspace", Icon: ReceiptText },
  { label: "Demand Forecasting", href: "/dashboard/forecasts", keywords: "sales demand MA28", group: "Workspace", Icon: ChartNoAxesCombined },
  { label: "Suppliers", href: "/dashboard/suppliers", keywords: "vendors contacts terms", group: "Management", Icon: Truck },
  { label: "Purchase Orders", href: "/dashboard/purchase-orders", keywords: "procurement delivery receiving", group: "Management", Icon: ClipboardList },
] as const;

type DashboardDestination = (typeof implemented)[number]["label"];

const destinations: CommandDestination[] = [
  ...implemented.map(({ label, href, keywords }) => ({ label, href, keywords })),
  { label: "StockPilot home", href: "/", keywords: "landing" },
  ...groups.flatMap(({ modules }) => modules.map(([label]) => ({ label, planned: true as const }))),
];

function Navigation({ collapsed = false, current, onNavigate }: {
  collapsed?: boolean; current: DashboardDestination; onNavigate?: () => void;
}) {
  return (
    <>
      <div className="sidebar-brand"><Brand /></div>
      <nav className="sidebar-nav" aria-label="Workspace navigation">
        {groups.map(({ name, modules }) => (
          <div key={name} className="nav-group">
            <h2 className="eyebrow">{name}</h2>
            <ul>
              {implemented.filter((entry) => entry.group === name).map(({ label, href, Icon }) => {
                const active = current === label;
                const link = (
                  <Link href={href} className={active ? "nav-item active" : "nav-item"}
                    aria-current={active ? "page" : undefined} onNavigate={onNavigate}>
                    <Icon size={18} aria-hidden /><span className="nav-label">{label}</span>
                  </Link>
                );
                return <li key={href}>{collapsed ? <Tooltip side="right" content={label}>{link}</Tooltip> : link}</li>;
              })}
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

// macOS WebKit includes links in Option+Tab traversal. Radix loops ordinary
// Tab at the dialog edges, but leaves modified Tab to the browser.
function loopDrawerOptionTab(event: KeyboardEvent<HTMLDivElement>) {
  if (event.key !== "Tab" || !event.altKey || event.ctrlKey || event.metaKey ||
    event.defaultPrevented || event.nativeEvent.isComposing) return;

  const controls = event.currentTarget.querySelectorAll<HTMLElement>("button:not(:disabled), a[href]");
  const first = controls[0];
  const last = controls[controls.length - 1];
  const focused = event.currentTarget.ownerDocument.activeElement;
  const target = event.shiftKey && focused === first ? last :
    !event.shiftKey && focused === last ? first : undefined;
  if (target) {
    event.preventDefault();
    target.focus();
  }
}

export function DashboardShell({ email, initialCollapsed, current = "Overview", children }: {
  email: string;
  initialCollapsed: boolean;
  current?: DashboardDestination;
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
      <a className="skip-link" href="#overview">{current === "Overview" ? "Skip to overview" : "Skip to " + current.toLowerCase()}</a>
      <aside id="sidebar" className="dashboard-sidebar">
        <Navigation current={current} collapsed={collapsed} />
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
                onKeyDown={loopDrawerOptionTab}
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
                <Navigation current={current} onNavigate={() => {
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
                {current !== "Overview" && <li className="breadcrumb-parent"><Link href="/dashboard">Overview</Link><ChevronRight size={12} aria-hidden /></li>}
                <li aria-current="page">{current}</li>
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
