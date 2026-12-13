import Link from "next/link";
import { ArrowUp, ArrowUpRight } from "lucide-react";
import { Brand } from "@/components/brand";
import { ThemeSwitch } from "@/components/theme-switch";
import { buttonClassName } from "@/components/ui/button";
import { MobileMenu } from "./mobile-menu";

function ProductLinks() {
  return (
    <>
      <a href="#problem">The problem</a>
      <a href="#how-it-works">How it works</a>
      <a href="#demo">Try demo</a>
      <a href="#capabilities">Capabilities</a>
    </>
  );
}

function AccountLinks() {
  return (
    <>
      <Link href="/login">Sign in</Link>
      <Link href="/register" className={buttonClassName("secondary")}>
        Create account <ArrowUpRight size={16} aria-hidden />
      </Link>
    </>
  );
}

export function LandingHeader() {
  return (
    <header className="site-header">
      <a className="landing-skip" href="#main">Skip to content</a>
      <div className="landing-width landing-nav">
        <Brand />
        <nav aria-label="Product" className="product-links"><ProductLinks /></nav>
        <div className="landing-actions">
          <ThemeSwitch />
          <nav aria-label="Account" className="account-links"><AccountLinks /></nav>
          <MobileMenu>
            <ProductLinks />
            <AccountLinks />
          </MobileMenu>
        </div>
      </div>
    </header>
  );
}

export function LandingFooter() {
  return (
    <footer className="landing-width landing-nav">
      <Brand />
      <nav aria-label="Footer" className="product-links"><ProductLinks /></nav>
      <a className="back-top" href="#top">Back to top <ArrowUp size={16} aria-hidden /></a>
    </footer>
  );
}
