import { NextResponse, type NextRequest } from "next/server";
import { createServerSupabaseClient, hasRecoverySession } from "@/lib/supabase/server";

export async function GET(request: NextRequest) {
  function finish(path: string) {
    // Keep the exact browser origin (including 127.0.0.1 vs localhost).
    const response = new NextResponse(null, { status: 303, headers: { Location: path } });
    response.headers.set("Cache-Control", "private, no-store");
    response.headers.set("Referrer-Policy", "no-referrer");
    return response;
  }

  const code = request.nextUrl.searchParams.get("code");
  if (!code || code.length > 1024) return finish("/login?error=callback");

  const client = await createServerSupabaseClient("write");
  if (!client) return finish("/login?error=config");
  const result = await client.auth.exchangeCodeForSession(code).catch(() => null);
  if (!result?.data.session) return finish("/login?error=callback");

  // The signed authentication method selects the destination. Ignore
  // arbitrary callback query parameters, including next and redirect_to.
  return finish((await hasRecoverySession(client)) ? "/reset-password" : "/dashboard");
}
