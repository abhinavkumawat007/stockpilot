import Link from "next/link";
import { AuthForm } from "@/components/auth-form";
import { AuthPage } from "@/components/auth-page";
import { getAuthErrorMessage } from "@/lib/auth";
import { redirectIfSignedIn } from "@/lib/supabase/server";

export const metadata = { title: "Forgot password", robots: { index: false, follow: true } };

export default async function ForgotPasswordPage({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  await redirectIfSignedIn();
  const { error } = await searchParams;
  return (
    <AuthPage
      title="Forgot your password?"
      description="Enter the email you use for StockPilot to request a password reset link."
      footer={<Link href="/login">Back to sign in</Link>}
    >
      <AuthForm mode="forgot" initialError={getAuthErrorMessage(error)} />
    </AuthPage>
  );
}
