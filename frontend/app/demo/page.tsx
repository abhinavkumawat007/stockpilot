import Link from "next/link";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import { Brand } from "@/components/brand";
import { InventoryArt } from "@/components/inventory-art";
import { ThemeSwitch } from "@/components/theme-switch";
import { buttonClassName } from "@/components/ui/button";
import { Tour } from "./tour";
import "./tour.css";

export const metadata = {
  title: "Product tour",
  description: "Follow one sample product through inventory, purchasing, sales forecasting and replenishment. No sign-in required.",
};

export default function Demo() {
  return <div className="tour">
    <header><Brand prefetch={false}/><ThemeSwitch/></header>
    <main>
      <p className="eyebrow">Tour · Read-only · Synthetic data</p>
      <h1>From shelf to <span>reorder.</span></h1>
      <p>How many bearings should you order when a delivery is already on the way?</p>
      <Tour><InventoryArt/></Tour>
    </main>
    <footer>
      <Link href="/" prefetch={false}><ArrowLeft size={16} aria-hidden/> Back to home</Link>
      <Link className="underline" href="/#demo" prefetch={false}>Try the sample calculator</Link>
      <Link className={buttonClassName()} href="/login" prefetch={false}>Open StockPilot <ArrowUpRight size={16} aria-hidden/></Link>
    </footer>
  </div>;
}
