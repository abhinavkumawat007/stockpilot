import Link from "next/link";
import { buttonClassName } from "@/components/ui/button";
import { AuthForm } from "@/components/auth-form";
import { AuthPage } from "@/components/auth-page";
import { canResetPassword } from "@/lib/supabase/server";

export const metadata = { title: "Reset password", robots: { index: false, follow: true } };

export default async function ResetPasswordPage() {
  const canReset = await canResetPassword();
  return (
    <AuthPage
      title={canReset ? "Choose a new password" : "Reset link required"}
      description={canReset
        ? "Use a unique password with at least eight characters."
        : "Request a new link and open it in this browser to reset your password."}
      footer={<Link href="/login">Back to sign in</Link>}
    >
      {canReset ? <AuthForm mode="reset" /> : (
        <Link href="/forgot-password" className={buttonClassName("primary", "w-full")}>Request a new link</Link>
      )}
    </AuthPage>
  );
}
