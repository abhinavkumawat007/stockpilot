import { useState } from "react";
import { Package, RotateCcw, ScanLine, SlidersHorizontal, Trash2, Warehouse } from "lucide-react";
import { AnimatedNumber } from "@/components/animations/animated-number";
import { MetricCard, SectionHeader } from "@/components/dashboard";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardContent, CardFooter } from "@/components/ui/card";
import { Checkbox, Switch } from "@/components/ui/checkbox";
import { Dialog, DialogClose, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { Alert, Progress, StatusBadge, type Tone } from "@/components/ui/feedback";
import { Sheet, SheetClose, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";

const presets = [
  ["Slide", "motion-rise"], ["Scale", "motion-scale"],
  ["Fade", "motion-fade"], ["Stagger", "motion-stagger"],
];

function EntranceExamples() {
  const [replay, setReplay] = useState(0);
  const [loading, setLoading] = useState(false);
  return (
    <Card interactive className="preview-panel">
      <SectionHeader title="Entrance presets" actions={
        <div className="preview-row">
          <Switch label="Show skeletons" checked={loading} onChange={(event) => setLoading(event.target.checked)} />
          <Button variant="secondary" onClick={() => setReplay(replay + 1)}>
            <RotateCcw size={15} /> Replay
          </Button>
        </div>
      } />
      <Tabs defaultValue="Slide">
        <TabsList aria-label="Entrance preset">
          {presets.map(([name]) => <TabsTrigger key={name} value={name}>{name}</TabsTrigger>)}
        </TabsList>
        {presets.map(([name, preset]) => (
          <TabsContent key={name} value={name}>
            <div key={replay} className={`lab-steps ${preset}`}>
              {loading ? (
                <><span className="sr-only" role="status">Loading sample</span><Skeleton /><Skeleton /><Skeleton /></>
              ) : (
                <>
                  <span><ScanLine size={18} /> Scan</span>
                  <span><Package size={18} /> Pack</span>
                  <span><Warehouse size={18} /> Store</span>
                </>
              )}
            </div>
          </TabsContent>
        ))}
      </Tabs>
    </Card>
  );
}

export function MotionLab() {
  const [updated, setUpdated] = useState(false);
  const progress = updated ? 87 : 64;
  return (
    <section className="motion-lab" aria-label="Motion Lab">
      <SectionHeader
        title="Motion Lab"
        description="Sample data only. Update the figures to preview counters and progress."
        actions={
          <>
            <StatusBadge>
              <span className="motion-reduce:hidden">Motion enabled</span>
              <span className="motion-safe:hidden">Reduced motion</span>
            </StatusBadge>
            <Button onClick={() => setUpdated(!updated)}>Update sample</Button>
          </>
        }
      />
      <div className="lab-values">
        <MetricCard title="Unit count" value={updated ? 1862 : 1284} animateValue />
        <Card aria-label="Decimal">
          <h3>Decimal · de-DE</h3>
          <AnimatedNumber className="metric" value={updated ? 2450.75 : 1240.5} locale="de-DE"
            format={{ minimumFractionDigits: 2 }} duration={0.7} />
        </Card>
        <Card aria-label="Currency">
          <h3>Currency · USD</h3>
          <AnimatedNumber className="metric" value={updated ? 1784.25 : 1328.5}
            format={{ style: "currency", currency: "USD" }} />
        </Card>
        <Card aria-label="Percentage">
          <h3>Percentage</h3>
          <AnimatedNumber className="metric" value={progress / 100} format={{ style: "percent" }} duration={0.3} />
        </Card>
      </div>
      <EntranceExamples />
      <div className="preview-panels">
        <Actions progress={progress} />
        <Feedback />
      </div>
    </section>
  );
}

function Actions({ progress }: { progress: number }) {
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
        <div className="preview-row justify-between text-nav"><span>Determinate</span><span className="font-mono">{progress}%</span></div>
        <Progress label="Determinate" value={progress} />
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
