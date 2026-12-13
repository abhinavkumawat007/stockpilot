import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Brand } from "@/components/brand";
import { ThemeSwitch } from "@/components/theme-switch";
import { configurationError, isSupabaseConfigured } from "@/lib/supabase/config";
import { Card, CardFooter } from "@/components/ui/card";
import { Alert } from "@/components/ui/feedback";
import "./auth.css";

type AuthPageProps = {
  title: string;
  description: string;
  children: ReactNode;
  footer?: ReactNode;
};

export function AuthPage({ title, description, children, footer }: AuthPageProps) {
  return (
    <div className="auth-layout">
      <header className="site-header">
        <div className="container-width flex items-center justify-between">
          <Brand />
          <ThemeSwitch />
        </div>
      </header>
      <main className="auth-content">
        <Card className="auth-card motion-scale">
          <h1>{title}</h1>
          <p className="auth-description">{description}</p>
          {isSupabaseConfigured() ? children : (
            <Alert tone="danger">{configurationError}</Alert>
          )}
          {footer && <CardFooter className="auth-footer">{footer}</CardFooter>}
        </Card>
        <Link className="auth-back-link" href="/"><ArrowLeft size={14} /> Back to StockPilot</Link>
      </main>
    </div>
  );
}
