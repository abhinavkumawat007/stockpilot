import type { NextConfig } from "next";

const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
if (key && key !== "your_publishable_key" && !/^sb_publishable_[\w-]+$/.test(key)) {
  throw new Error("Expected a Supabase publishable key. Check frontend/.env.local.");
}

const config: NextConfig = {
  devIndicators: false,
  logging: {
    serverFunctions: false,
    incomingRequests: { ignore: [/\/auth\/(?:callback|recovery)/] },
  },
  // Browser tests run alongside the local development server.
  distDir: process.env.NEXT_DIST_DIR === ".next-auth-test" ? ".next-auth-test" : ".next",
};

export default config;
