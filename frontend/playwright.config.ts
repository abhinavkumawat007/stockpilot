import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:3100";

export default defineConfig({
  testDir: "./tests",
  testMatch: ["public.spec.ts", "demo-scenario.spec.ts", "product-demo.spec.ts", "dashboard-metrics.spec.ts", "demand-analytics.spec.ts", "inventory-health.spec.ts"],
  use: { baseURL, channel: process.env.PLAYWRIGHT_CHANNEL },
  webServer: {
    command: "npm run start -- --hostname 127.0.0.1 --port 3100",
    url: baseURL,
    reuseExistingServer: false,
  },
});
