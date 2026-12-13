"use client";

import { Copy, Ellipsis, ExternalLink, Search, Trash2 } from "lucide-react";
import { useState } from "react";
import { SectionHeader } from "@/components/dashboard";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CommandPalette } from "@/components/ui/interactive/command-palette";
import { ConfirmDialog } from "@/components/ui/interactive/confirm-dialog";
import { DateRangePicker, type DateRange, validateDateRange } from "@/components/ui/interactive/date-range-picker";
import { DropdownMenu } from "@/components/ui/interactive/dropdown-menu";
import { FileUpload } from "@/components/ui/interactive/file-upload";
import { Slider } from "@/components/ui/interactive/slider";

export function InteractiveControlsLab() {
  const [range, setRange] = useState<DateRange>({ start: "", end: "" });
  const [file, setFile] = useState<File | null>(null);
  const [adjustment, setAdjustment] = useState(0);
  const [menuAction, setMenuAction] = useState("");
  const [confirmed, setConfirmed] = useState(0);
  return (
    <section className="interactive-lab" aria-label="Interactive Controls Lab">
      <SectionHeader title="Interactive Controls Lab" description="Sample interactions for testing inputs, navigation, and confirmation." />
      <div className="interactive-lab-grid">
        <Card className="interactive-lab-panel">
          <h3>Navigation and actions</h3>
          <div className="interactive-row">
            <CommandPalette destinations={[
              { label: "StockPilot home", href: "/", keywords: "public landing" },
              { label: "Overview", href: "/dashboard", keywords: "workspace" },
              { label: "Inventory", planned: true },
            ]} trigger={<Button variant="outline" aria-keyshortcuts="Control+K Meta+K"><Search size={16} aria-hidden /> Open command palette</Button>} />
            <DropdownMenu trigger={<Button variant="secondary"><Ellipsis size={17} aria-hidden /> Sample actions</Button>}
              items={[
                { id: "duplicate", label: "Duplicate sample", icon: <Copy size={15} />, onSelect: () => setMenuAction("Sample duplicate selected.") },
                { id: "export", label: "Export sample", icon: <ExternalLink size={15} />, disabled: true, onSelect: () => {} },
                { id: "divider", separator: true },
                { id: "discard", label: "Discard sample", icon: <Trash2 size={15} />, destructive: true, onSelect: () => setMenuAction("Sample discard selected.") },
              ]} />
          </div>
          {menuAction && <p className="interactive-note" role="status">{menuAction}</p>}
        </Card>
        <Card className="interactive-lab-panel">
          <DateRangePicker value={range} onChange={setRange} today="2026-12-13" />
          {range.start && range.end && !validateDateRange(range) &&
            <p className="interactive-note" role="status">Selected range {range.start} through {range.end}</p>}
        </Card>
        <Card className="interactive-lab-panel">
          <h3>Local CSV selection</h3>
          <FileUpload file={file} onChange={setFile} maxBytes={1_024} />
        </Card>
        <Card className="interactive-lab-panel">
          <h3>Sample adjustment</h3>
          <Slider label="Demand adjustment" min={-20} max={20} step={5} unit="%" value={adjustment} onChange={setAdjustment} />
          <div className="interactive-row">
            <ConfirmDialog title="Reset sample adjustment?" description="This sets the local sample adjustment back to zero."
              destructive confirmLabel="Reset adjustment" trigger={<Button variant="outline">Reset sample</Button>}
              onConfirm={async () => {
                await new Promise<void>((resolve) => window.setTimeout(resolve, 800));
                setAdjustment(0);
                setConfirmed((count) => count + 1);
              }} />
          </div>
          {confirmed > 0 && <p role="status" className="interactive-note">Sample resets completed: {confirmed}</p>}
        </Card>
      </div>
    </section>
  );
}
