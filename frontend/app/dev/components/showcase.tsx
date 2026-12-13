"use client";

import { useRef, useState } from "react";
import { BarChart3, Box, Clock3, Layers3, SlidersHorizontal, Table2, Tag, Trash2 } from "lucide-react";
import { Brand } from "@/components/brand";
import { ThemeSwitch } from "@/components/theme-switch";
import { ChartCard, MetricCard, PageHeader, SectionHeader } from "@/components/dashboard";
import { Button, IconButton } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader } from "@/components/ui/card";
import { Checkbox, Switch } from "@/components/ui/checkbox";
import { Dialog, DialogClose, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { Alert, Progress, StatusBadge, type Tone } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/input";
import { Sheet, SheetClose, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ToastProvider, useToast } from "@/components/ui/toast";
import { Tooltip } from "@/components/ui/tooltip";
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

function Actions() {
  const notify = useToast();
  return (
    <Card className="preview-panel">
      <CardHeader><SectionHeader title="Actions and overlays" /></CardHeader>
      <CardContent className="preview-row">
        <Button onClick={() => notify({ title: "Preview saved", description: "Sample notification only.", tone: "success" })}>
          Show toast
        </Button>
        <Sheet>
          <SheetTrigger asChild>
            <Button variant="secondary"><SlidersHorizontal size={16} /> Open sheet</Button>
          </SheetTrigger>
          <SheetContent title="Display options" description="Preview active and disabled selection controls.">
            <div className="grid justify-items-start gap-3 mt-5">
              <Switch label="Show totals" defaultChecked />
              <Switch label="Automatic updates" disabled />
              <Checkbox label="Group by week" />
              <Checkbox label="Use sample data" defaultChecked disabled />
              <SheetClose asChild><Button variant="secondary">Done</Button></SheetClose>
            </div>
          </SheetContent>
        </Sheet>
        <Dialog>
          <DialogTrigger asChild>
            <Button variant="destructive"><Trash2 size={16} /> Discard draft</Button>
          </DialogTrigger>
          <DialogContent title="Discard draft?" description="This example only dismisses the dialog.">
            <div className="preview-row mt-6 justify-end">
              <DialogClose asChild><Button variant="secondary">Cancel</Button></DialogClose>
              <DialogClose asChild><Button variant="destructive">Discard</Button></DialogClose>
            </div>
          </DialogContent>
        </Dialog>
        <Button loading>Saving…</Button>
        <Button variant="secondary" disabled>Disabled</Button>
      </CardContent>
      <CardFooter className="grid gap-3">
        <div className="preview-row justify-between text-nav"><span>Determinate</span><span className="font-mono">64%</span></div>
        <Progress label="Determinate" value={64} />
        <span className="text-nav">Indeterminate</span>
        <Progress label="Indeterminate" />
      </CardFooter>
    </Card>
  );
}

const tones = ["neutral", "success", "warning", "danger", "info"] as const;
const messages: Record<Tone, string> = {
  neutral: "The preview is read-only.",
  success: "The sample is ready.",
  warning: "Some sample fields are missing.",
  danger: "The sample could not be loaded.",
  info: "Select a status to preview the corresponding alert.",
};

function Feedback() {
  const [tone, setTone] = useState<Tone>("info");
  const notify = useToast();
  return (
    <Card className="preview-panel">
      <CardHeader><SectionHeader title="Status and feedback" /></CardHeader>
      <CardContent className="preview-row">
        {tones.map((item) => (
          <button key={item} type="button" aria-pressed={item === tone} onClick={() => setTone(item)}>
            <StatusBadge tone={item} className="capitalize">{item}</StatusBadge>
          </button>
        ))}
      </CardContent>
      <CardFooter className="grid gap-4 justify-items-start">
        <Alert tone={tone}>{messages[tone]}</Alert>
        <Button variant="outline" onClick={() => notify({ tone, title: messages[tone] })}>Preview notification</Button>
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
        <div className="preview-panels">
          <Actions />
          <Feedback />
        </div>
      </main>
    </ToastProvider>
  );
}
