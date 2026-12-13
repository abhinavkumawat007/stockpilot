import Link from "next/link";
import { ArrowUpRight, Boxes, ChartSpline, PackageCheck, SlidersHorizontal } from "lucide-react";
import { buttonClassName } from "@/components/ui/button";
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
  ["Check availability", "Line up sales with stock records to flag the hours when the shelf was empty."],
  ["Estimate demand", "Use sales patterns and seasonal changes to show a range of likely demand for each product."],
  ["Plan the next order", "Compare that range with stock on hand, incoming orders and supplier lead times before deciding what to buy."],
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
        <p className="story-detail">The planned workflow follows a single product through three steps.</p>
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
  { Icon: Boxes, title: "Inventory tracking", detail: "See what’s available, reserved and on the way for each product." },
  { Icon: ChartSpline, title: "Demand forecasting", detail: "Compare expected demand with past sales and see where estimates are uncertain." },
  { Icon: PackageCheck, title: "Reorder suggestions", detail: "Review when to order, how much to buy and the assumptions behind each suggestion." },
  { Icon: SlidersHorizontal, title: "What-if scenarios", detail: "Check how a late delivery or a change in demand could affect stock levels." },
];

export function Capabilities() {
  return (
    <section className="landing-band" id="capabilities" aria-labelledby="capabilities-title">
      <div className="landing-width capability-layout">
        <div>
          <p className="eyebrow"><span>04</span> Capabilities</p>
          <h2 id="capabilities-title">On the roadmap.</h2>
          <p className="story-detail">Inventory tracking comes first. Forecasts and reorder suggestions will build on those records.</p>
        </div>
        <dl>
          {capabilities.map(({ Icon, title, detail }) => (
            <div key={title}>
              <dt><Icon size={23} strokeWidth={1.6} aria-hidden />{title}</dt>
              <dd>{detail}</dd>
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
      <div className="account-stripes" aria-hidden />
      <div className="landing-width">
        <p className="eyebrow"><span className="landing-stripes" aria-hidden />Available now</p>
        <h2 id="access-title">Explore StockPilot.</h2>
        <p className="story-detail">
          Create an account to open your private overview, check service connections and see which tools are coming next.
        </p>
        <div className="hero-actions">
          <Link className={buttonClassName()} href="/register">
            Create account <ArrowUpRight size={18} aria-hidden />
          </Link>
          <Link className={buttonClassName("secondary")} href="/login">Sign in</Link>
        </div>
      </div>
    </section>
  );
}
