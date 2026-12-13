"use client";

import { useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { Info, RotateCcw, SlidersHorizontal } from "lucide-react";
import { MetricCard } from "@/components/dashboard/metric-card";
import { Button, IconButton } from "@/components/ui/button";
import { Slider } from "@/components/ui/interactive/slider";
import { chartNumber } from "@/components/charts/format";
import { calculateScenario, defaults, inventory } from "./demo-scenario";
import { DemandPreview } from "./demand-preview";
import "./product-demo.css";

const percent = new Intl.NumberFormat("en-US", { signDisplay: "exceptZero" });
const Tooltip = dynamic(() => import("@/components/ui/tooltip").then((mod) => mod.Tooltip), { ssr: false });

function Explanation({ active, leadTime, demand, reorder }: {
  active: boolean;
  leadTime: number;
  demand: number;
  reorder: number;
}) {
  const [showMath, setShowMath] = useState(false);
  const quantity = `${chartNumber(reorder)} ${reorder === 1 ? "unit" : "units"}`;
  return (
    <div className="demo-explanation">
      <div className="demo-help">
        {active && (
          <Tooltip content={showMath ? "Show explanation" : "Show reorder calculation"}>
            <IconButton label="Reorder calculation" aria-pressed={showMath} onClick={() => setShowMath(!showMath)}>
              <Info size={17} aria-hidden />
            </IconButton>
          </Tooltip>
        )}
      </div>
      <p role="status" aria-atomic="true">
        {showMath ? (
          <>{chartNumber(demand)} demand + {inventory.safetyStock} safety stock − {inventory.onHand} on hand.
            With a minimum of zero, reorder <strong>{quantity}</strong>.</>
        ) : reorder > 0 ? (
          <>Reorder <strong>{quantity}</strong> to cover {chartNumber(demand)} units of demand over {leadTime} days and keep {inventory.safetyStock} in reserve.</>
        ) : (
          <><strong>No reorder needed.</strong> Stock covers {chartNumber(demand)} units of demand over {leadTime} days with at least {inventory.safetyStock} in reserve.</>
        )}
      </p>
    </div>
  );
}

export function ProductDemo() {
  const [panel, setPanel] = useState<HTMLDivElement | null>(null);
  const [active, setActive] = useState(false);
  const [change, setChange] = useState(defaults.change);
  const [leadTime, setLeadTime] = useState(defaults.leadTime);
  const { points, demand, reorder } = useMemo(() => calculateScenario(change, leadTime), [change, leadTime]);

  useEffect(() => {
    if (!panel || active || !("IntersectionObserver" in window)) return;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) setActive(true);
    }, { rootMargin: "400px 0px" });
    observer.observe(panel);
    return () => observer.disconnect();
  }, [panel, active]);

  function reset() {
    setChange(defaults.change);
    setLeadTime(defaults.leadTime);
  }

  return (
    <section className="landing-width product-demo" id="demo" aria-labelledby="demo-title">
      <div className="demo-heading">
        <div>
          <p className="eyebrow"><span>03</span> Interactive demo</p>
          <h2 id="demo-title">See demand <span>before it arrives.</span></h2>
        </div>
        <p className="story-detail">
          What if sales pick up or a delivery takes longer? Adjust demand or lead time to see how many units you’d reorder.
        </p>
      </div>

      <div className="demo-panel" ref={setPanel} onFocus={() => setActive(true)} onPointerDown={() => setActive(true)}>
        <DemandPreview points={points} leadTime={leadTime} demand={demand} active={active} />
        <fieldset className="demo-controls" disabled={!panel} aria-label="What-if scenario">
          <div className="demo-controls-title">
            <h3><SlidersHorizontal size={18} aria-hidden /> What-if scenario</h3>
            <Button variant="ghost" aria-label="Reset scenario" onClick={reset}><RotateCcw size={14} aria-hidden /> Reset</Button>
          </div>
          <div className="demo-range">
            <Slider label="Expected demand change" min={-30} max={50} value={change}
              formatValue={(value) => percent.format(value) + "%"} onChange={setChange} />
            <div aria-hidden><span>−30%</span><span>+50%</span></div>
          </div>
          <div className="demo-range">
            <Slider label="Supplier lead time" min={2} max={14} value={leadTime} unit="days" onChange={setLeadTime} />
            <div aria-hidden><span>2 days</span><span>14 days</span></div>
          </div>
          <dl className="demo-stock">
            <div><dt>On hand</dt><dd>{inventory.onHand} units</dd></div>
            <div><dt>Safety stock</dt><dd>{inventory.safetyStock} units</dd></div>
            <div><dt>Incoming</dt><dd>{inventory.incoming} units</dd></div>
          </dl>
        </fieldset>

        <div className="demo-results">
          <MetricCard title="Lead-time demand" heading="h3" value={demand} animateValue comparison="units" />
          <MetricCard title="Reorder quantity" heading="h3" value={reorder} animateValue comparison={reorder === 1 ? "unit" : "units"} />
          <Explanation active={active} leadTime={leadTime} demand={demand} reorder={reorder} />
        </div>
      </div>
      <p className="demo-note">This simplified example uses sample data. It makes no model predictions and places no orders.</p>
      <noscript><p className="demo-note">Showing the default scenario. Enable JavaScript to adjust demand and lead time.</p></noscript>
    </section>
  );
}
