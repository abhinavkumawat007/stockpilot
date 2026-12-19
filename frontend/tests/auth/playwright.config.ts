import { defineConfig } from "@playwright/test";
import { resolve } from "node:path";
import { authOrigin, siteOrigin, testKey, testRecoverySecret } from "./provider";

export default defineConfig({
  testDir: "..",
  testMatch: ["auth/auth.spec.ts", "components.spec.ts", "charts.spec.ts", "data-table.spec.ts", "interactive-controls.spec.ts"],
  // One loopback Auth server per test. Never attach to a developer's Next.js process.
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  use: { baseURL: siteOrigin, channel: process.env.PLAYWRIGHT_CHANNEL },
  webServer: {
    cwd: resolve(__dirname, "../.."),
    command: "npm run dev -- --hostname 127.0.0.1 --port 3101",
    url: siteOrigin,
    reuseExistingServer: false,
    env: {
      NEXT_DIST_DIR: ".next-auth-test",
      SITE_URL: siteOrigin,
      NEXT_PUBLIC_SUPABASE_URL: authOrigin,
      NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: testKey,
      STOCKPILOT_RECOVERY_SECRET: testRecoverySecret,
      NEXT_PUBLIC_API_URL: "http://localhost:8000",
    },
  },
});
