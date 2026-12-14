import Link from "next/link";
import { AuthForm } from "@/components/auth-form";
import { AuthPage } from "@/components/auth-page";

export const metadata = { title: "Create account", robots: { index: false, follow: true } };

export default function RegisterPage() {
  return (
    <AuthPage
      title="Create your account"
      description="Get started with your email and a password."
      footer={<>Already have an account? <Link href="/login">Sign in</Link></>}
    >
      <AuthForm mode="signup" />
    </AuthPage>
  );
}
