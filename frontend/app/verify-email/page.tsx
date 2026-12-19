import Link from "next/link";
import { MailCheck } from "lucide-react";
import { AuthForm } from "@/components/auth-form";
import { AuthPage } from "@/components/auth-page";
import { Alert } from "@/components/ui/feedback";
import { getAuthErrorMessage } from "@/lib/auth";
import { getVerificationState } from "@/lib/auth-flow";
import { redirectIfSignedIn } from "@/lib/supabase/server";

export const metadata = { title: "Verify your email", robots: { index: false, follow: true } };

export default async function VerifyEmailPage({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  await redirectIfSignedIn();
  const { email, retryAt, now } = await getVerificationState();
  const { error } = await searchParams;
  return (
    <AuthPage
      title="Check your email"
      description="Verify your email address before accessing your StockPilot workspace."
      footer={<Link href="/login">Back to sign in</Link>}
    >
      <div className="auth-verification">
        <Alert icon={<MailCheck size={20} />}>
          If verification is needed, check your inbox and spam folder. Open the confirmation link in this browser.
        </Alert>
        <AuthForm mode="resend" initialEmail={email} initialRetryAt={retryAt} initialTime={now} initialError={getAuthErrorMessage(error)} />
      </div>
    </AuthPage>
  );
}
