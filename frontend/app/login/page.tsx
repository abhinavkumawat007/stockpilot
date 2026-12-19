import Link from "next/link";
import { AuthForm } from "@/components/auth-form";
import { AuthPage } from "@/components/auth-page";
import { redirectIfSignedIn } from "@/lib/supabase/server";
import { getAuthErrorMessage, getSafeRedirect } from "@/lib/auth";

export const metadata = { title: "Sign in", robots: { index: false, follow: true } };

type LoginPageProps = {
  searchParams: Promise<{ next?: string | string[]; error?: string | string[] }>;
};

export default async function LoginPage({ searchParams }: LoginPageProps) {
  await redirectIfSignedIn();
  const { next, error } = await searchParams;
  return (
    <AuthPage
      title="Welcome back"
      description="Sign in to your StockPilot workspace."
      footer={<>New to StockPilot? <Link href="/register">Create an account</Link></>}
    >
      <AuthForm
        mode="signin"
        next={getSafeRedirect(typeof next === "string" ? next : null)}
        initialError={getAuthErrorMessage(typeof error === "string" ? error : undefined)}
      />
    </AuthPage>
  );
}
