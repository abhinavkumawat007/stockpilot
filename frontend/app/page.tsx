import type { Metadata } from "next";
import { LandingHeader, LandingFooter } from "@/components/landing/navigation";
import { Hero } from "@/components/landing/hero";
import { ProductDemo } from "@/components/landing/product-demo";
import { Problem, Workflow, Capabilities, AccountAccess } from "@/components/landing/product-story";
import { ScrollStory } from "@/components/landing/scroll-story";
import "./home.css";

const title = "StockPilot | Inventory and demand planning";
const description = "Try a sample reorder decision and explore StockPilot’s plans for inventory tracking and demand forecasting.";

export const metadata: Metadata = {
  title,
  description,
  openGraph: { type: "website", siteName: "StockPilot", title, description },
};

export default function Home() {
  return (
    <div className="landing" id="top">
      <LandingHeader />
      <main id="main" tabIndex={-1}>
        <Hero />
        <ScrollStory>
          <Problem />
          <Workflow />
          <ProductDemo />
          <Capabilities />
          <AccountAccess />
        </ScrollStory>
      </main>
      <LandingFooter />
    </div>
  );
}
