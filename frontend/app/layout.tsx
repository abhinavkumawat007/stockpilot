import type { Metadata } from "next";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import { ThemeProvider } from "next-themes";
import { AnimationProvider } from "@/components/animations/provider";
import "./globals.css";
import "@/components/animations/motion.css";
import "@/components/ui/controls.css";
import "@/components/ui/overlays.css";

export const metadata: Metadata = {
  title: { default: "StockPilot | Inventory intelligence", template: "%s | StockPilot" },
  description: "Track retail inventory, estimate sales and plan replenishment using supplier terms.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body>
        <ThemeProvider attribute="class" defaultTheme="dark" enableSystem disableTransitionOnChange>
          <AnimationProvider>{children}</AnimationProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
