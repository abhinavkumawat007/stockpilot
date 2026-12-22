import { defineConfig } from "@playwright/test";
import { resolve } from "node:path";
import { authOrigin, siteOrigin, testKey, testRecoverySecret } from "../auth/provider";

export default defineConfig({
  testDir: ".",
  testMatch: ["inventory.spec.ts", "movements.spec.ts", "purchasing.spec.ts", "dashboard.spec.ts", "sales.spec.ts", "forecasts.spec.ts", "planning.spec.ts", "replenishment.spec.ts"],
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 12_000 },
  use: { baseURL: siteOrigin, actionTimeout: 12_000 },
  webServer: {
    command: "npm run dev -- --hostname 127.0.0.1 --port 3101",
    cwd: resolve(__dirname, "../.."),
    url: siteOrigin,
    reuseExistingServer: false,
    env: {
      NEXT_DIST_DIR: ".next-auth-test",
      SITE_URL: siteOrigin,
      NEXT_PUBLIC_SUPABASE_URL: authOrigin,
      NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: testKey,
      STOCKPILOT_RECOVERY_SECRET: testRecoverySecret,
      NEXT_PUBLIC_API_URL: "http://127.0.0.1:8105",
    },
  },
});
