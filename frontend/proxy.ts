import { createServerClient, type SetAllCookies } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { authCookieOptions, getSupabaseConfig } from "@/lib/supabase/config";

export async function proxy(request: NextRequest) {
  const protectedRoute = request.nextUrl.pathname.startsWith("/dashboard");
  const privateRoute = protectedRoute || request.nextUrl.pathname.startsWith("/api/inventory/");
  const headers = new Headers();
  if (privateRoute) headers.set("Cache-Control", "private, no-store");
  const settings = getSupabaseConfig();
  if (!settings) {
    return protectedRoute
      ? NextResponse.redirect(new URL("/login?error=config", request.url), { status: 303, headers })
      : NextResponse.next({ headers });
  }

  const cookies: Parameters<SetAllCookies>[0] = [];
  const supabase = createServerClient(settings.url, settings.publishableKey, {
    cookieOptions: authCookieOptions(request.headers.get("host") ?? ""),
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(changes, cacheHeaders) {
        cookies.push(...changes);
        for (const { name, value } of changes) request.cookies.set(name, value);
        for (const [key, value] of Object.entries(cacheHeaders)) headers.set(key, value);
      },
    },
  });
  const result = await supabase.auth.getClaims().catch(() => null);
  if (privateRoute) headers.set("Cache-Control", "private, no-store");

  // Forward rotated cookies both to this render and to the browser.
  const response = protectedRoute && !result?.data?.claims.sub
    ? NextResponse.redirect(new URL("/login", request.url), { status: 303, headers })
    : NextResponse.next({ request: { headers: request.headers }, headers });
  for (const { name, value, options } of cookies) response.cookies.set(name, value, options);
  return response;
}

export const config = {
  matcher: ["/dashboard/:path*", "/api/inventory/:path*", "/reset-password", "/login", "/register", "/forgot-password"],
};
