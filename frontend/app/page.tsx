import { LandingHeader, LandingFooter } from "@/components/landing/navigation";
import { Hero } from "@/components/landing/hero";
import { ProductDemo } from "@/components/landing/product-demo";
import { Problem, Workflow, Capabilities, AccountAccess } from "@/components/landing/product-story";
import { ScrollStory } from "@/components/landing/scroll-story";
import "./home.css";

export const metadata = {
  description: "Explore StockPilot’s plans for retail inventory tracking, demand forecasting and reordering. Create an account to access the overview today.",
};

export default function Home() {
  return (
    <div className="landing" id="top">
      <LandingHeader />
      <main id="main">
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
