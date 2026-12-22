import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { buttonClassName } from "@/components/ui/button";
import { DemandTrace, OrderPoint, ParcelConveyor, ScenarioPaths, StockRack } from "./capability-art";
import { PlanningDiagram } from "./planning-diagram";
import { StoryMotionToggle } from "./scroll-story";

export function Problem() {
  return (
    <section className="landing-band" id="problem" aria-labelledby="problem-title">
      <div className="landing-width story-split problem-story">
        <div>
          <p className="eyebrow"><span>01</span> The problem</p>
          <h2 id="problem-title">Sold out by noon.<br /><span>Then what?</span></h2>
        </div>
        <div>
          <p>A receipt records a sale. It can’t tell you how many shoppers came looking after the shelf was empty.</p>
          <p className="story-detail">
            Reorder based on sales alone and you risk running short again.
            Buy too much and you tie up cash in stock that sits.
          </p>
        </div>
      </div>
    </section>
  );
}

const steps = [
  ["Check availability", "Review recorded stock and check which supplier deliveries are still outstanding."],
  ["Estimate demand", "Use the average of 28 verified sales days to estimate daily sales for the next four weeks."],
  ["Plan the next order", "Review a suggested quantity based on stock, expected sales, incoming orders and supplier lead time."],
];

export function Workflow() {
  return (
    <section className="landing-width story-split workflow" id="how-it-works" aria-labelledby="workflow-title">
      <div>
        <div className="workflow-heading">
          <p className="eyebrow"><span>02</span> How it works</p>
          <StoryMotionToggle />
        </div>
        <h2 id="workflow-title">From sale to reorder.</h2>
        <p className="story-detail">Follow one product from its stock count to a reorder decision.</p>
        <ol>
          {steps.map(([title, detail], index) => (
            <li key={title} data-step={index + 1}>
              <span className="step-rule" aria-hidden />
              <h3>{title}</h3>
              <p>{detail}</p>
            </li>
          ))}
        </ol>
      </div>
      <PlanningDiagram />
    </section>
  );
}

const capabilities = [
  {
    title: "Inventory intelligence",
    detail: "Track stock on hand, incoming deliveries and products that still need a count.",
    Drawing: StockRack,
  },
  {
    title: "Demand forecasting",
    detail: "Compare recorded sales with a 28-day moving average forecast.",
    Drawing: DemandTrace,
  },
  {
    title: "Intelligent reorder suggestions",
    detail: "See how supplier terms and your safety stock affect the suggested quantity.",
    Drawing: OrderPoint,
  },
  {
    title: "What-if scenario planning",
    detail: "Compare an on-time delivery with a late one before committing to an order.",
    Drawing: ScenarioPaths,
  },
];

export function Capabilities() {
  return (
    <section className="landing-band" id="capabilities" aria-labelledby="capabilities-title">
      <div className="landing-width capability-layout">
        <div className="capability-heading">
          <div>
            <p className="eyebrow"><span>04</span> Capabilities</p>
            <h2 id="capabilities-title">In your workspace.</h2>
          </div>
          <p className="story-detail">
            The demo uses a sample product. Your workspace uses your own records.
          </p>
        </div>
        <dl>
          {capabilities.map(({ Drawing, title, detail }) => (
            <div key={title}>
              <dt>{title}</dt>
              <dd>{detail}<Drawing /></dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}

export function AccountAccess() {
  return (
    <section className="account-access" aria-labelledby="access-title">
      <div className="landing-width">
        <p className="eyebrow"><span className="landing-stripes" aria-hidden />Available now</p>
        <h2 id="access-title">What would you <span>order next?</span></h2>
        <p className="story-detail">
          Create a private workspace and add your first product, or try the demo with sample data.
        </p>
        <div className="hero-actions">
          <Link className={buttonClassName()} href="/register" prefetch={false}>
            Create account <ArrowUpRight size={18} aria-hidden />
          </Link>
          <Link className={buttonClassName("secondary")} href="/login" prefetch={false}>Sign in</Link>
          <a className="demo-link" href="#demo">Try demo <ArrowUpRight size={16} aria-hidden /></a>
        </div>
      </div>
      <ParcelConveyor />
    </section>
  );
}
