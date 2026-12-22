"use client";
import Image from "next/image";

import { useState, type ReactNode } from "react";
import { ArrowLeft, ArrowRight, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

// Fixed, isolated Phase 9.5 example. No operational client or model runtime.
const steps = [
  {
    label: "Inventory", title: "Start with a count.",
    text: "Group the bearing under Drive systems and track it by SKU. An opening count establishes physical stock. Until someone counts it, the balance stays unknown.",
    value: "76", unit: "units on hand",
  },
  {
    label: "Sales", title: "Check every day.",
    text: "Record daily customer sales or import a CSV. Here, 28 complete days alternate between 8 and 9 units. A verified zero counts. A missing day blocks the forecast.",
    value: "238", unit: "units sold in 28 days",
  },
  {
    label: "Forecast", title: "Estimate daily sales.",
    text: "MA(28) divides 238 units by 28 days. Each of the next 28 days gets the same estimate. Actual sales may differ, especially if stock runs out.",
    value: "8.5", unit: "expected units per day",
  },
  {
    label: "Policy", title: "Set the buying rules.",
    text: "Link the supplier and approve its terms. Four calendar days of lead time plus seven days between reviews give 11 days to cover. The owner confirms no reservations.",
    value: "108.5", unit: "units targeted",
    facts: [["11 days × 8.5 units", "93.5"], ["Fixed safety stock", "+15"], ["Order-up-to target", "108.5"]],
  },
  {
    label: "Reorder", title: "Explain the order.",
    text: "A confirmed purchase order is due on day four. Subtract 24 incoming and 76 on hand from the 108.5-unit target. The supplier minimum and pack size determine the suggestion. Purchasing stays manual.",
    value: "24", unit: "additional units suggested",
    facts: [["Uncovered gap", "8.5"], ["Raise to minimum", "19"], ["Round to packs of 6", "24"]],
  },
  {
    label: "Scenario", title: "Stress-test coverage.",
    text: "Baseline coverage turns negative on day 12. With 20% higher sales, a five-day delay and a hypothetical 24-unit order, the ending gap grows by 23.6 units. The delay affects timing. Both deliveries still arrive within 28 days. A modeled gap cannot confirm lost sales or a stockout.",
    value: "−138", unit: "Baseline",
  },
];

function SalesPlot({ forecast }: { forecast: boolean }) {
  return <div className="tour-plot">
    <div aria-hidden="true">{Array.from({ length: 28 }, (_, i) =>
      <i key={i} style={{ height: forecast ? "85%" : i % 2 ? "90%" : "80%" }}/>)}</div>
    <p>{forecast ? "Estimated · 8.5 units daily" : "Recorded · 8 or 9 units daily"}</p>
    <span>Day 01</span><span>Day 28</span>
  </div>;
}

export function Tour({ children }: { children: ReactNode }) {
  const [index, select] = useState(0);
  const step = steps[index];
  const last = index === steps.length - 1;
  return <>
    <div role="group" aria-label="Tour steps" className="tour-steps">
      {steps.map(({ label }, i) => <button key={label} aria-pressed={index === i} onClick={() => select(i)}>
        <span>0{i + 1}</span>{label}
      </button>)}
    </div>
    <section className="tour-stage panel" aria-label="Synthetic example">
      <div className="tour-visual">
        {index === 0 && children}
        {(index === 1 || index === 2) && <SalesPlot forecast={index === 2}/>}
        {step.facts && <dl>{step.facts.map(([label, value]) =>
          <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>}
        {last && <a href="/demo-coverage.png">
          <Image unoptimized src="/demo-coverage.png" alt="28-day baseline with a 15-unit buffer. First deficit on day 12. Later coverage is conditional." width="737" height="550"/>
          View baseline at full size ↗
        </a>}
      </div>
      <div className="tour-copy">
        <p className="eyebrow">BRG-6204 · Sample product</p>
        <div aria-live="polite" aria-atomic="true">
          <h2>{step.title}</h2>
          {last ? <div className="tour-comparison">
            <p>Day 28 · Projected net coverage</p>
            <dl>
              <div><dt>{step.unit}</dt><dd><strong>{step.value}</strong> units</dd></div>
              <div><dt>What-if</dt><dd>−161.6 units</dd></div>
            </dl>
          </div> : <p className="tour-value"><strong>{step.value}</strong> {step.unit}</p>}
          <p>{step.text}</p>
        </div>
        <div className="tour-controls">
          <Button variant="outline" disabled={!index} onClick={() => select(index - 1)}><ArrowLeft size={16} aria-hidden/> Back</Button>
          <Button onClick={() => select(last ? 0 : index + 1)}>
            {last ? <>Restart <RotateCcw size={16} aria-hidden/></> : <>Next <ArrowRight size={16} aria-hidden/></>}
          </Button>
        </div>
      </div>
    </section>
  </>;
}
