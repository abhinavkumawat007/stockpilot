import { NextResponse, type NextRequest } from "next/server";
import { clearAuthFlow, getAuthFlow } from "@/lib/auth-flow";
import { createServerSupabaseClient, getConfirmedUser, hasRecoverySession } from "@/lib/supabase/server";

export async function GET(request: NextRequest) {
  function finish(path: string) {
    return new NextResponse(null, {
      status: 303,
      headers: { Location: path, "Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer" },
    });
  }

  const flow = await getAuthFlow();
  const failed = () => finish(
    flow === "oauth"
      ? request.nextUrl.searchParams.get("error") === "access_denied" ? "/login?error=oauth-cancelled" : "/login?error=oauth"
      : flow === "signup" ? "/verify-email?error=expired"
      : flow === "recovery" ? "/forgot-password?error=expired" : "/login?error=callback",
  );
  const code = request.nextUrl.searchParams.get("code");
  if (!code || code.length > 1024 || request.nextUrl.searchParams.has("error")) return failed();

  const client = await createServerSupabaseClient("write");
  if (!client) return finish("/login?error=config");
  const result = await client.auth.exchangeCodeForSession(code).catch(() => null);
  if (!result?.data.session) return failed();
  const verified = await client.auth.getClaims().catch(() => null);
  const user = await getConfirmedUser(client);
  if (!user || user.id !== verified?.data?.claims.sub) {
    await client.auth.signOut({ scope: "local" }).catch(() => null);
    return finish("/login?error=auth");
  }

  await clearAuthFlow();
  // Destination is derived from signed claims, never callback parameters.
  return finish((await hasRecoverySession(client)) ? "/reset-password" : "/dashboard");
}
