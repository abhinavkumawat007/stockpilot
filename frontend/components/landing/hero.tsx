import Link from "next/link";
import { ArrowDown, ArrowDownRight, ArrowRight } from "lucide-react";
import { InventoryArt } from "@/components/inventory-art";
import { buttonClassName } from "@/components/ui/button";

function ParcelDrawing() {
  return (
    <div className="parcel-drawing" aria-hidden="true">
      <InventoryArt />
      <svg className="parcel-leaders" viewBox="0 0 620 530" fill="none">
        <path d="M397 94 449 42h34M194 398l-57 57H98" stroke="currentColor" />
        <circle cx="397" cy="94" r="3" fill="var(--mark)" />
        <circle cx="194" cy="398" r="3" fill="var(--mark)" />
      </svg>
      <span className="parcel-label parcel-selected">Selected SKU</span>
      <span className="parcel-label parcel-stock">On-hand stock</span>
    </div>
  );
}

export function Hero() {
  return (
    <section className="hero" aria-labelledby="hero-title">
      <div className="landing-width">
        <div className="hero-stage">
          <div className="hero-copy motion-rise">
            <p className="eyebrow"><span className="landing-stripes" aria-hidden />Inventory intelligence</p>
            <h1 id="hero-title">Know what sells. <span>Before it sells.</span></h1>
            <p className="intro">
              StockPilot will use sales history and stock levels to help retailers decide what to reorder, how much, and when.
            </p>
            <div className="hero-actions">
              <Link href="/register" className={buttonClassName()}>
                Get started <ArrowRight size={18} aria-hidden />
              </Link>
              <a href="#how-it-works" className={buttonClassName("secondary")}>
                How it works <ArrowDownRight size={18} aria-hidden />
              </a>
            </div>
          </div>
          <ParcelDrawing />
        </div>
        <div className="hero-baseline">
          <a href="#problem" className="eyebrow"><ArrowDown size={16} aria-hidden /> Scroll to explore</a>
          <span className="hero-scale" aria-hidden />
          <span className="eyebrow" aria-hidden="true">Fig. 01 <span>/</span> Inventory model</span>
        </div>
      </div>
    </section>
  );
}
