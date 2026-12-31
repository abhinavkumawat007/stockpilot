import type { NextConfig } from "next";

const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
if (key && key !== "your_publishable_key" && !/^sb_publishable_[\w-]+$/.test(key)) {
  throw new Error("Expected a Supabase publishable key. Check frontend/.env.local.");
}

function originOf(value?: string) {
  if (!value || !URL.canParse(value)) return null;
  const parsed = new URL(value);
  return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.origin : null;
}

function buildCspReportOnly() {
  const apiOrigin = originOf(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000");
  const supabaseOrigin = originOf(process.env.NEXT_PUBLIC_SUPABASE_URL);
  const connectSources = ["'self'", apiOrigin, supabaseOrigin].filter(Boolean).join(" ");
  const formActions = ["'self'", supabaseOrigin].filter(Boolean).join(" ");
  const scriptSources = process.env.NODE_ENV === "production"
    ? "'self' 'unsafe-inline'"
    : "'self' 'unsafe-inline' 'unsafe-eval'";
  // Report-Only mode while observing GSAP, Motion, ECharts and next-themes before nonce-based enforcement.
  return [
    "default-src 'self'",
    "base-uri 'self'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    `form-action ${formActions}`,
    "img-src 'self' data: blob:",
    "font-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    `script-src ${scriptSources}`,
    `connect-src ${connectSources}`,
  ].join("; ");
}

const httpsSite = process.env.SITE_URL?.startsWith("https://") ?? false;

const config: NextConfig = {
  devIndicators: false,
  logging: {
    serverFunctions: false,
    incomingRequests: { ignore: [/\/auth\/(?:callback|recovery)/] },
  },
  async headers() {
    const shared = [
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
      { key: "Content-Security-Policy-Report-Only", value: buildCspReportOnly() },
      // HSTS is emitted only when SITE_URL is HTTPS (TLS termination layer is preferred in production).
      ...(httpsSite ? [{ key: "Strict-Transport-Security", value: "max-age=31536000" }] : []),
    ];
    return [
      {
        source: "/auth/:path*",
        headers: [...shared, { key: "Referrer-Policy", value: "no-referrer" }],
      },
      {
        source: "/((?!auth/).*)",
        headers: [...shared, { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" }],
      },
    ];
  },
  // Browser tests run alongside the local development server.
  distDir: process.env.NEXT_DIST_DIR === ".next-auth-test" ? ".next-auth-test" : ".next",
};

export default config;
