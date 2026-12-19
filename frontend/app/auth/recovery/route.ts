import { NextResponse, type NextRequest } from "next/server";
import { clearAuthFlow } from "@/lib/auth-flow";
import { isRecoveryConfigured, setRecoveryGrant } from "@/lib/recovery-grant";
import { createServerSupabaseClient, getConfirmedUser } from "@/lib/supabase/server";

export async function GET(request: NextRequest) {
  function finish(path: string) {
    return new NextResponse(null, {
      status: 303,
      headers: { Location: path, "Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer" },
    });
  }

  const params = request.nextUrl.searchParams;
  const tokenHash = params.get("token_hash");
  const invalid = "/forgot-password?error=recovery-expired";
  if (params.getAll("token_hash").length !== 1 || params.getAll("type").length !== 1 ||
    params.get("type") !== "recovery" || !tokenHash || !/^[A-Za-z0-9_-]{16,512}$/.test(tokenHash)) {
    return finish(invalid);
  }

  const client = await createServerSupabaseClient("write");
  if (!client || !isRecoveryConfigured()) return finish("/forgot-password?error=recovery-unavailable");

  // The provider validates expiry, purpose and single use. The browser that
  // requested the email is not needed for this exchange.
  const result = await client.auth.verifyOtp({ token_hash: tokenHash, type: "recovery" }).catch(() => null);
  if (!result?.data.session || result.error) return finish(invalid);

  // Verify the exact token issued by the recovery exchange. An ordinary
  // authenticated session (including OTP sign-in) cannot mint this grant.
  const verified = await client.auth.getClaims(result.data.session.access_token).catch(() => null);
  const claims = verified?.data?.claims;
  const user = await getConfirmedUser(client);
  if (!claims?.session_id || !user || user.id !== claims.sub || result.data.user?.id !== claims.sub) {
    await client.auth.signOut({ scope: "local" }).catch(() => null);
    return finish(invalid);
  }
  await clearAuthFlow();
  if (!(await setRecoveryGrant(claims))) {
    await client.auth.signOut({ scope: "local" }).catch(() => null);
    return finish(invalid);
  }

  // Ignore caller-provided redirect destinations and remove the token from the URL.
  return finish("/reset-password");
}
