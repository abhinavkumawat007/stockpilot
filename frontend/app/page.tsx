import Link from "next/link";
import { ArrowRight, ArrowUpRight, Boxes, ChartSpline, PackageCheck } from "lucide-react";
import { Brand } from "@/components/brand";
import { ThemeSwitch } from "@/components/theme-switch";
import { InventoryArt } from "@/components/inventory-art";
import { buttonClassName } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import "./home.css";

const roadmap = [
  { Icon: Boxes, title: "Inventory tracking", detail: "See what’s on hand, what’s on order, and which items are running low." },
  { Icon: ChartSpline, title: "Demand forecasting", detail: "Use past sales and seasonal patterns to estimate how much you’ll sell." },
  { Icon: PackageCheck, title: "Smart restocking", detail: "Plan when to reorder and how much to buy based on supplier lead times." },
];

export default function Home() {
  return (
    <div className="landing">
      <header className="site-header">
        <div className="container-width flex items-center justify-between gap-3">
          <Brand />
          <nav aria-label="Account" className="site-actions flex items-center">
            <ThemeSwitch />
            <Link className="sign-in" href="/login">Sign in</Link>
            <Link className={buttonClassName("secondary", "register")} href="/register">
              Create account <ArrowUpRight size={16} aria-hidden />
            </Link>
          </nav>
        </div>
      </header>
      <main className="container-width">
        <section className="hero">
          <div className="hero-copy motion-rise">
            <p className="eyebrow"><span /> Inventory intelligence</p>
            <h1>Predict demand.<br />Prevent stockouts.<br /><span>Optimize inventory.</span></h1>
            <p className="intro">
              StockPilot brings inventory, sales, and demand forecasts together to help you plan your next order.
            </p>
            <div className="hero-actions flex flex-wrap items-center">
              <Link href="/register" className={buttonClassName()}>
                Get started <ArrowRight size={18} aria-hidden />
              </Link>
              <Link href="/login" className={buttonClassName("secondary")}>Sign in</Link>
            </div>
          </div>
          <InventoryArt />
        </section>
        <section className="roadmap" aria-labelledby="roadmap-title">
          <h2 id="roadmap-title" className="eyebrow">On the roadmap</h2>
          <div className="feature-grid motion-stagger">
            {roadmap.map(({ Icon, title, detail }) => (
              <Card key={title} className="feature">
                <Icon aria-hidden size={23} strokeWidth={1.65} />
                <h3>{title}</h3>
                <p>{detail}</p>
              </Card>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
