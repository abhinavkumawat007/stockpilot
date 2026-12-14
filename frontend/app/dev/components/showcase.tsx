"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { BarChart3, Box, Clock3, Layers3, Table2, Tag } from "lucide-react";
import { Brand } from "@/components/brand";
import { ThemeSwitch } from "@/components/theme-switch";
import { ChartCard, MetricCard, PageHeader, SectionHeader } from "@/components/dashboard";
import { Button, buttonClassName, IconButton } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader } from "@/components/ui/card";
import { Checkbox, Switch } from "@/components/ui/checkbox";
import { Input, Select } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ToastProvider } from "@/components/ui/toast";
import { Tooltip } from "@/components/ui/tooltip";
import { ChartLab } from "./chart-lab";
import { InteractiveControlsLab } from "./interactive-controls-lab";
import { DataTableLab } from "./data-table-lab";
import { MotionLab } from "./motion-lab";
import "./showcase.css";

const periods = {
  Week: { labels: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], values: [42, 56, 38, 67, 58, 84, 72] },
  Month: { labels: ["W1", "W2", "W3", "W4"], values: [216, 324, 327, 417] },
};

function SampleChart({ period, table }: { period: keyof typeof periods; table: boolean }) {
  const { labels, values } = periods[period];
  if (table) {
    return (
      <table className="preview-table">
        <caption className="sr-only">Sample units received</caption>
        <thead><tr><th>Period</th><th>Units</th></tr></thead>
        <tbody>{labels.map((label, i) => <tr key={label}><td>{label}</td><td>{values[i]}</td></tr>)}</tbody>
      </table>
    );
  }
  return (
    <ul className="preview-bars" aria-label="Sample units received">
      {labels.map((label, i) => (
        <li key={label}>
          <span>{label}</span>
          <div style={{ height: `${(values[i] / Math.max(...values)) * 72}%` }}>
            <span>{values[i]}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}

const states = ["Preview", "Loading", "Empty", "Error"];

function DataExamples() {
  const previewTab = useRef<HTMLButtonElement>(null);
  const [state, setState] = useState("Preview");
  const [period, setPeriod] = useState<keyof typeof periods>("Week");
  const [table, setTable] = useState(false);
  const loading = state === "Loading";
  const label = table ? "Show bar chart" : "Show data table";

  return (
    <Tabs value={state} onValueChange={setState}>
      <PageHeader
        title="Component library"
        description="Development only. All examples use sample data."
        actions={
          <TabsList aria-label="Data state">
            {states.map((name) => (
              <TabsTrigger key={name} value={name} ref={name === "Preview" ? previewTab : undefined}>
                {name}
              </TabsTrigger>
            ))}
          </TabsList>
        }
      />
      {states.map((name) => (
        <TabsContent key={name} value={name} className="preview-data">
          <div className="preview-metrics">
            <MetricCard
              title="Units received" icon={<Box size={18} />} value={state === "Preview" ? "1,284" : null}
              error={state === "Error" ? "Couldn’t load sample receipts" : undefined}
              change={8.4} comparison="vs. last month" loading={loading}
              sparkline={
                <svg width="90" height="28" viewBox="0 0 90 28" aria-hidden>
                  <path d="M1 24 14 17 28 21 40 13 53 16 66 6 78 10 89 2" fill="none" stroke="var(--chart-series)" strokeWidth={2} />
                </svg>
              }
            />
            <MetricCard
              title="Processing time" icon={<Clock3 size={18} />} value={state === "Preview" ? "42 min" : null}
              change={-3.2} trend="down" comparison="vs. last month" loading={loading}
            />
            <MetricCard title="Stock on hand" icon={<Layers3 size={18} />} missingLabel="Inventory counts needed" loading={loading} />
          </div>
          <ChartCard
            title="Receiving volume"
            description="Units received by period"
            actions={
              <Tooltip content={label}>
                <IconButton label={label} variant="outline" disabled={state !== "Preview"} onClick={() => setTable(!table)}>
                  {table ? <BarChart3 size={17} /> : <Table2 size={17} />}
                </IconButton>
              </Tooltip>
            }
            filters={
              <Select label="Period" value={period} disabled={state !== "Preview"}
                onChange={(event) => setPeriod(event.target.value === "Week" ? "Week" : "Month")}>
                <option>Week</option>
                <option>Month</option>
              </Select>
            }
            loading={loading}
            empty={state === "Empty"}
            error={state === "Error" ? "The sample series could not be loaded." : undefined}
            onRetry={() => previewTab.current?.focus()}
          >
            <SampleChart period={period} table={table} />
          </ChartCard>
          <FieldExamples />
        </TabsContent>
      ))}
    </Tabs>
  );
}

function FieldExamples() {
  const [name, setName] = useState("Receiving");
  return (
    <Card className="preview-panel">
      <CardHeader><SectionHeader title="Form controls" /></CardHeader>
      <CardContent className="grid gap-4">
        <Input
          label="View name" icon={<Tag size={16} />} value={name}
          description="Enter at least three characters."
          error={name.trim().length < 3 ? "View name is too short." : undefined}
          required minLength={3} onChange={(event) => setName(event.target.value)}
        />
        <Input label="Workspace" disabled value="Sample workspace" />
        <div className="preview-row">
          <Checkbox label="Include labels" defaultChecked />
          <Switch label="Compact view" />
        </div>
      </CardContent>
      <CardFooter className="preview-row">
        <Button variant="outline" onClick={() => setName("Receiving")}>Restore default</Button>
        <Button variant="ghost" onClick={() => setName("")}>Clear</Button>
      </CardFooter>
    </Card>
  );
}

export function Showcase() {
  return (
    <ToastProvider>
      <header className="site-header">
        <div className="container-width flex items-center justify-between">
          <Brand />
          <ThemeSwitch />
        </div>
      </header>
      <main className="container-width showcase">
        <DataExamples />
        <MotionLab />
        <ChartLab />
        <DataTableLab />
        <InteractiveControlsLab />
        <section className="mt-gutter" aria-label="Dashboard Lab">
          <SectionHeader title="Dashboard Lab" description="Preview the inventory overview with sample data."
            actions={<Link href="/dev/components?lab=dashboard" className={buttonClassName("secondary")}>Open Dashboard Lab</Link>} />
        </section>
      </main>
    </ToastProvider>
  );
}
