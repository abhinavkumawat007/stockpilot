import Link from "next/link";
import { AuthForm } from "@/components/auth-form";
import { AuthPage } from "@/components/auth-page";
import { redirectIfSignedIn } from "@/lib/supabase/server";

export const metadata = { title: "Create account", robots: { index: false, follow: true } };

export default async function RegisterPage() {
  await redirectIfSignedIn();
  return (
    <AuthPage
      title="Create your account"
      description="Create a workspace with Google or your email."
      footer={<>Already have an account? <Link href="/login">Sign in</Link></>}
    >
      <AuthForm mode="signup" />
    </AuthPage>
  );
}
