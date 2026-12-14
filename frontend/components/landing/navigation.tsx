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
    <footer className="site-footer">
      <div className="landing-width">
        <div className="footer-brand">
          <Brand />
          <p>Inventory and demand planning</p>
        </div>
        <nav aria-label="Footer product">
          <p className="eyebrow">Product</p>
          <ProductLinks />
        </nav>
        <nav aria-label="Footer account">
          <p className="eyebrow">Account</p>
          <Link href="/register">Create account</Link>
          <Link href="/login">Sign in</Link>
        </nav>
        <a className="back-top" href="#top">Back to top <ArrowUp size={17} aria-hidden /></a>
      </div>
    </footer>
  );
}
