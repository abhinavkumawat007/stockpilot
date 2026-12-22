import { expect, test as base, type Page } from "@playwright/test";
import { once } from "node:events";
import { createHmac } from "node:crypto";
import { createServerClient } from "@supabase/ssr";
import { authOrigin, createProvider, siteOrigin, testKey, testRecoverySecret } from "./provider";

type Account = ReturnType<typeof createProvider>["state"];

const test = base.extend<{ account: Account }>({
  account: async ({ baseURL, page }, provide) => {
    if (baseURL !== siteOrigin) throw new Error("Run with tests/auth/playwright.config.ts");
    const { server, state } = createProvider();
    const { hostname, port } = new URL(authOrigin);
    server.listen(Number(port), hostname);
    await once(server, "listening");
    try {
      await page.route("**/*", (route) =>
        [siteOrigin, authOrigin].includes(new URL(route.request().url()).origin) ? route.continue() : route.abort(),
      );
      await page.route("**/api/inventory/dashboard/overview", (route) => route.fulfill({
        status: 503, json: { detail: "Overview service unavailable." },
      }));
      await provide(state);
    } finally {
      server.close();
      server.closeAllConnections();
    }
  },
});

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });

async function signIn(page: Page, account: Account) {
  await page.goto("/login?next=%2F%2Fexample.test");
  await page.locator('input[name="email"]').fill(account.email);
  await page.locator('input[name="password"]').fill(account.password);
  await button(page, "Sign in").click();
  await expect(page).toHaveURL("/dashboard");
  await expect(button(page, "Account menu")).toBeVisible();
}

async function requestRecovery(page: Page, account: Account) {
  await page.goto("/forgot-password");
  await page.getByLabel("Email").fill(account.email);
  await button(page, "Send reset link").click();
  await expect(page.getByRole("status").filter({ hasText: /email/i })).toBeVisible();
}

async function submitNewPassword(page: Page, password: string) {
  await page.locator('input[name="password"]').fill(password);
  await page.locator('input[name="confirmPassword"]').fill(password);
  await button(page, "Update password").click();
  await expect(page).toHaveURL("/dashboard");
}

test("registration requires email confirmation and a matching PKCE verifier", async ({ page, account }) => {
  await page.goto("/register");
  await page.locator('input[name="email"]').fill(account.email);
  await page.locator('input[name="password"]').fill(account.password);
  await page.locator('input[name="confirmPassword"]').fill(account.password);
  await button(page, "Create account").click();
  await expect(page).toHaveURL("/verify-email");
  await expect(page.getByRole("button", { name: /Resend in/ })).toBeDisabled();
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login/);
  await page.getByLabel("Email").fill(account.email);
  await page.locator('input[name="password"]').fill(account.password);
  await button(page, "Sign in").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Incorrect email or password");
  await page.goto("/verify-email");
  await expect(page.getByRole("status").filter({ hasText: /email|inbox/i })).toBeVisible();
  const callback = new URL(account.callback);
  callback.searchParams.set("next", "//example.test");
  callback.searchParams.set("redirect_to", "https://example.test");
  const exchange = page.waitForResponse((response) => new URL(response.url()).pathname === "/auth/callback");
  await page.goto(callback.href);
  const response = await exchange;
  expect(response.status()).toBe(303);
  expect(response.headers()["cache-control"]).toContain("private, no-store");
  expect(response.headers()["referrer-policy"]).toBe("no-referrer");
  await expect(page).toHaveURL("/dashboard");
  await expect(button(page, "Account menu")).toBeVisible();

  await button(page, "Account menu").click();
  await button(page, "Sign out").click();
  await expect(page).toHaveURL("/login");
  const replay = await page.request.get(callback.href, { maxRedirects: 0 });
  expect(replay.status()).toBe(303);
  expect(replay.headers().location).toBe("/login?error=callback");
  expect((await page.request.get("/api/inventory/workspace")).status()).toBe(401);
});

test("sign-in stays local, refresh persists and sign-out protects the dashboard", async ({ page, account }) => {
  await signIn(page, account);
  await page.reload();
  await expect(button(page, "Account menu")).toBeVisible();
  expect(account.refreshes).toBe(1);
  await button(page, "Account menu").click();
  await expect(page.getByRole("banner").getByText(account.email, { exact: true })).toBeVisible();
  await button(page, "Sign out").click();
  await expect(page).toHaveURL(/\/login(\?|$)/);
  expect(account.logouts).toBe(1);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login(\?|$)/);
});

test("token-hash recovery works in the initiating browser and authorizes only its session", async ({ page, account }) => {
  account.recoverySessionLifetime = 10; // Refresh the access token inside the recovery window.
  await requestRecovery(page, account);
  const callback = new URL(account.callback);
  expect(callback.pathname).toBe("/auth/recovery");
  callback.searchParams.set("next", "https://example.test");
  const exchange = page.waitForResponse((response) => new URL(response.url()).pathname === "/auth/recovery");
  await page.goto(callback.href);
  const response = await exchange;
  expect(response.status()).toBe(303);
  expect(response.headers().location).toBe("/reset-password");
  expect(response.headers()["cache-control"]).toContain("private, no-store");
  expect(response.headers()["referrer-policy"]).toBe("no-referrer");
  await expect(page).toHaveURL("/reset-password");
  await expect(page.getByRole("heading", { name: "Choose a new password" })).toBeVisible();
  const grant = (await page.context().cookies(siteOrigin)).find(({ name }) => name === "stockpilot_recovery_grant");
  if (!grant) throw new Error("Recovery grant missing");
  expect(grant.httpOnly).toBe(true);
  expect(grant.sameSite).toBe("Lax");
  await page.reload();
  await expect(page.getByLabel("Confirm password")).toBeVisible();
  expect(account.refreshes).toBeGreaterThan(0);
  const changed = "New!" + account.password;
  const submission = page.waitForRequest((request) =>
    request.method() === "POST" && new URL(request.url()).pathname === "/reset-password");
  await submitNewPassword(page, changed);
  const action = await submission;
  expect(account.password).toBe(changed);
  expect(account.passwordUpdates).toBe(1);
  expect((await page.context().cookies(siteOrigin)).some(({ name }) => name === grant.name)).toBe(false);
  await page.goto("/reset-password");
  await expect(page.locator('input[name="password"]')).toHaveCount(0);
  await page.goto("/dashboard");
  await button(page, "Account menu").click();
  await button(page, "Sign out").click();
  await expect(page).toHaveURL("/login");
  await signIn(page, account);

  // Even a genuine grant copied from a different session must be rejected.
  await page.context().addCookies([grant]);
  await page.goto("/reset-password");
  await expect(page.locator('input[name="password"]')).toHaveCount(0);
  const actionId = action.headers()["next-action"];
  const contentType = action.headers()["content-type"];
  const payload = action.postDataBuffer();
  if (!actionId || !contentType || !payload) throw new Error("Expected a server-action request");
  const rejected = await page.request.post("/reset-password", {
    headers: { "Next-Action": actionId, "Content-Type": contentType, Origin: siteOrigin },
    data: payload,
  });
  expect(rejected.ok()).toBe(true);
  expect(await rejected.text()).toContain("This reset link is invalid or expired");
  expect(account.passwordUpdates).toBe(1);

  // A valid ordinary OTP JWT is not recovery authorization.
  const authCookie = (await page.context().cookies(siteOrigin)).find(({ name }) => /^sb-127-auth-token$/.test(name));
  if (!authCookie) throw new Error("Expected the test Supabase session cookie");
  const otp = account.ordinaryOtpSession();
  const value = "base64-" + Buffer.from(JSON.stringify(otp.session)).toString("base64url");
  await page.context().addCookies([{ ...authCookie, value }]);
  await page.goto("/reset-password");
  await expect(page.locator('input[name="password"]')).toHaveCount(0);

  // A correctly signed grant with an elapsed deadline is also unusable,
  // even if a stale cookie survives in the browser.
  const expiresAt = Math.floor(Date.now() / 1000) - 1;
  const expiredMac = createHmac("sha256", Buffer.from(testRecoverySecret, "hex"))
    .update(JSON.stringify(["stockpilot-password-recovery-v1", authOrigin, otp.subject, otp.sessionId, expiresAt]))
    .digest("base64url");
  await page.context().addCookies([{ ...grant, value: expiresAt + "." + expiredMac }]);
  await page.reload();
  await expect(page.locator('input[name="password"]')).toHaveCount(0);
  expect(account.passwordUpdates).toBe(1);
});

test("a recovery link works without the requesting browser's cookies and rejects replay", async ({ page, browser, account }) => {
  await requestRecovery(page, account);
  const link = account.callback;
  const receiving = await browser.newContext({ baseURL: siteOrigin, viewport: { width: 390, height: 844 } });
  try {
    const other = await receiving.newPage();
    await other.route("**/*", (route) =>
      [siteOrigin, authOrigin].includes(new URL(route.request().url()).origin) ? route.continue() : route.abort());
    await other.route("**/api/inventory/dashboard/overview", (route) => route.fulfill({
      status: 503, json: { detail: "Overview service unavailable." },
    }));
    expect(await receiving.cookies(siteOrigin)).toEqual([]);
    await other.goto(link);
    await expect(other).toHaveURL("/reset-password");
    await expect(other.getByLabel("Confirm password")).toBeVisible();
    const password = "CrossBrowser!" + account.password;
    await submitNewPassword(other, password);
    expect(account.password).toBe(password);
    expect(account.recoveryVerifications).toBe(1);
    // The original browser still has its PKCE verifier, but the token is used.
    await page.goto(link);
    await expect(page).toHaveURL("/forgot-password?error=recovery-expired");
    await expect(page.getByRole("main").getByRole("alert")).toContainText("invalid, expired or already used");
    expect((await page.request.get("/api/inventory/workspace")).status()).toBe(401);
    expect(account.passwordUpdates).toBe(1);
  } finally {
    await receiving.close();
  }
});

test("expired, malformed and wrong-purpose recovery links fail without changing a password", async ({ page, account }) => {
  await requestRecovery(page, account);
  const callback = new URL(account.callback);
  callback.searchParams.set("type", "signup");
  await page.goto(callback.href);
  await expect(page).toHaveURL("/forgot-password?error=recovery-expired");
  expect(account.recoveryVerifications).toBe(0);
  await page.goto("/auth/recovery?type=recovery&token_hash=bad");
  await expect(page).toHaveURL("/forgot-password?error=recovery-expired");
  expect(account.recoveryVerifications).toBe(0);
  account.expireRecoveryLink();
  await page.goto(account.callback);
  await expect(page).toHaveURL("/forgot-password?error=recovery-expired");
  expect(account.recoveryVerifications).toBe(1);
  await page.goto("/reset-password");
  await expect(page.getByRole("heading", { name: "Reset link required" })).toBeVisible();
  expect(account.passwordUpdates).toBe(0);
  expect((await page.request.get("/api/inventory/workspace")).status()).toBe(401);
});

test("a legacy PKCE recovery link still works in its requesting browser", async ({ page, account }) => {
  account.legacyRecoveryTemplate = true;
  await requestRecovery(page, account);
  expect(new URL(account.callback).pathname).toBe("/auth/callback");
  await page.goto(account.callback);
  await expect(page).toHaveURL("/reset-password");
  const password = "Legacy!" + account.password;
  await submitNewPassword(page, password);
  expect(account.password).toBe(password);
});

test("sidebar, mobile navigation and service status refresh", async ({ page, account }) => {
  let ready = false;
  let reachable = true;
  await page.route("http://localhost:8000/api/v1/*", (route) => {
    if (!reachable) return route.abort();
    const health = route.request().url().endsWith("/health");
    return route.fulfill({
      headers: { "Access-Control-Allow-Origin": siteOrigin },
      status: health || ready ? 200 : 503,
      json: health
        ? { status: "ok", service: "stockpilot-api", version: "0.1.0" }
        : ready
          ? { status: "ok", database: "connected" }
          : { status: "unavailable", database: "unavailable" },
    });
  });
  await signIn(page, account);
  await expect(page.getByText("Forecasts by product")).toBeVisible();
  await expect(page.getByText("Overview unavailable", { exact: true })).toBeVisible();
  await expect(page.getByRole("status", { name: "FastAPI" })).toHaveText("Connected");
  await expect(page.getByRole("status", { name: "PostgreSQL" })).toHaveText("Not verified");
  ready = true;
  await button(page, "Refresh service status").click();
  await expect(page.getByText("Connected", { exact: true })).toHaveCount(2);
  await expect(page.getByText("Overview unavailable", { exact: true })).toBeVisible();
  reachable = false;
  await button(page, "Refresh service status").click();
  await expect(page.getByRole("status", { name: "FastAPI" })).toHaveText("Unavailable");
  await expect(page.getByRole("status", { name: "PostgreSQL" })).toHaveText("Not verified");
  await expect(page.getByText("Overview unavailable", { exact: true })).toBeVisible();
  await button(page, "Collapse sidebar").click();
  await button(page, "Expand sidebar").click();
  await page.setViewportSize({ width: 390, height: 844 });
  const root = page.locator("html");
  await expect(root).toHaveClass(/\bdark\b/);
  await expect.poll(() => root.evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(390);
  await page.getByRole("radio", { name: "Dark" }).focus();
  await page.keyboard.press("ArrowLeft");
  await expect(root).toHaveClass(/\blight\b/);
  await expect.poll(() => root.evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(390);
  await page.setViewportSize({ width: 320, height: 760 });
  await expect.poll(() => root.evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(320);
  await button(page, "Open navigation").click();
  await expect(page.getByRole("dialog", { name: "Navigation" })).toBeVisible();
  await expect.poll(() => root.evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(320);
  await expect(page.getByRole("link", { name: "Overview" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Suppliers", exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(button(page, "Close navigation")).toBeHidden();
  await expect(button(page, "Open navigation")).toBeFocused();
});

test("the signed-in overview reserves controls and never substitutes lab data", async ({ page, account }) => {
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await signIn(page, account);
  const main = page.getByRole("main");
  await expect(main.getByRole("heading", { level: 1 })).toHaveText("Inventory overview");
  await expect(main.getByText("Overview unavailable", { exact: true })).toBeVisible();
  for (const label of ["Date range", "Filters"]) await expect(button(page, label)).toBeDisabled();
  for (const name of ["Products", "Stock on hand", "Low stock", "Open orders"]) {
    const metric = main.getByRole("article", { name, exact: true });
    await expect(metric).toHaveAttribute("data-missing", "true");
    await expect(metric.locator(".metric")).toContainText("Unavailable");
    await expect(metric.locator(".card-footer")).toContainText("Couldn’t load metric");
  }
  for (const [name, reason] of [
    ["Demand intelligence", "Forecasts by product"],
    ["Inventory health", "Unable to load chart"],
    ["Stockout risk", "Risk not assessed"],
    ["Replenishment insights", "Product reorder planning"],
    ["Recent inventory activity", "Unable to load chart"],
  ]) {
    await expect(main.getByRole("article", { name })).toContainText(reason);
  }
  await expect(main.locator(".health-legend dd")).toHaveCount(0);
  await expect(main.locator(".echart-plot, .metric-change, .sparkline-trace, .health-track > span")).toHaveCount(0);
  await expect(main).not.toContainText(/Sample workspace|LED workshop strip|Illustrative data|118,460|118\.5K/);
  await page.setViewportSize({ width: 320, height: 780 });
  const definition = button(page, "About Low stock");
  await definition.focus();
  await expect(page.getByRole("tooltip")).toContainText("Out-of-stock products are excluded");
  await definition.press("Escape");
  await expect(page.getByRole("tooltip")).toHaveCount(0);
  await expect(definition).toBeFocused();
  await page.getByRole("radio", { name: "System" }).press("Space");
  await expect(page.locator("html")).toHaveClass(/\blight\b/);
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveClass(/\bdark\b/);
  await page.getByRole("link", { name: "Skip to overview" }).press("Enter");
  await expect(main).toBeFocused();
  await page.keyboard.press("Meta+k");
  await expect(page.getByRole("combobox")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(main).toBeFocused();
});

test("dashboard fits audit widths in light and dark themes", async ({ page, account }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await signIn(page, account);
  await expect(page.getByText("Forecasts by product")).toBeVisible();
  await expect(page.getByText("Overview unavailable", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Inventory", exact: true })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  for (const theme of ["Dark", "Light"]) {
    await page.getByRole("radio", { name: theme, exact: true }).press("Space");
    await expect(page.locator("html")).toHaveClass(new RegExp(theme.toLowerCase()));
    for (const width of [320, 375, 390, 768, 1024, 1440, 1920]) {
      await page.setViewportSize({ width, height: 840 });
      const parts = await page.locator(".dashboard-topbar").evaluate((bar) => {
        const [location, actions] = Array.from(bar.children, (element) => element.getBoundingClientRect());
        return { page: document.documentElement.scrollWidth, locationEnd: location.right, actionsStart: actions.left };
      });
      expect(parts.page, theme + " at " + width + "px").toBeLessThanOrEqual(width);
      expect(parts.locationEnd).toBeLessThanOrEqual(parts.actionsStart);
      const columns = await page.locator(".overview-metrics, .overview-analysis").evaluateAll((grids) =>
        grids.map((grid) => getComputedStyle(grid).gridTemplateColumns.split(" ").length));
      expect(columns).toEqual([width >= 1440 ? 4 : 2, width < 768 ? 1 : 2]);
    }
  }
});

test("desktop sidebar restores its preference and exposes collapsed labels", async ({ page, account }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (/hydrat/i.test(message.text())) errors.push(message.text());
  });
  await signIn(page, account);
  const sidebar = page.locator("#sidebar");
  const nav = sidebar.getByRole("navigation", { name: "Workspace navigation" });
  await expect(page.getByRole("navigation", { name: "Breadcrumb" }).locator("[aria-current]")).toHaveText("Overview");
  await expect(nav.getByRole("link")).toHaveCount(8);
  await expect(nav).not.toContainText(/Sales Analytics|Model Lab|Alerts|Datasets|Planned/);
  await button(page, "Collapse sidebar").press("Enter");
  await expect(button(page, "Expand sidebar")).toHaveAttribute("aria-expanded", "false");
  const overview = nav.getByRole("link", { name: "Overview", exact: true });
  await overview.focus();
  await expect(page.getByRole("tooltip")).toHaveText("Overview");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("tooltip")).toBeHidden();
  await nav.getByRole("link", { name: "Settings" }).hover();
  await expect(page.getByRole("tooltip")).toHaveText("Settings");

  const response = await page.reload();
  expect(await response?.text()).toContain('class="dashboard-shell sidebar-collapsed"');
  await expect(sidebar).toHaveCSS("width", "68px");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(page.locator(".dashboard-shell")).toHaveCSS("transition-duration", "0s");
  await button(page, "Expand sidebar").press("Enter");
  await expect(sidebar).toHaveCSS("width", "248px");
  await page.reload();
  await expect(button(page, "Collapse sidebar")).toHaveAttribute("aria-expanded", "true");
  expect(errors).toEqual([]);
});

test("mobile navigation closes on selection and returns focus when widened", async ({ page, account, browserName }) => {
  await signIn(page, account);
  await button(page, "Collapse sidebar").click();
  await page.setViewportSize({ width: 320, height: 570 });
  const trigger = button(page, "Open navigation");
  const drawer = page.getByRole("dialog", { name: "Navigation" });
  const close = button(page, "Close navigation");
  const home = drawer.getByRole("link", { name: "StockPilot home" });
  const overview = drawer.getByRole("link", { name: "Overview", exact: true });
  const inventory = drawer.getByRole("link", { name: "Inventory", exact: true });
  const forecasts = drawer.getByRole("link", { name: "Demand Forecasting", exact: true });
  const salesHistory = drawer.getByRole("link", { name: "Sales History", exact: true });
  const replenishment = drawer.getByRole("link", { name: "Replenishment", exact: true });
  const suppliers = drawer.getByRole("link", { name: "Suppliers", exact: true });
  const orders = drawer.getByRole("link", { name: "Purchase Orders", exact: true });
  const settings = drawer.getByRole("link", { name: "Settings" });
  // macOS WebKit's native link traversal uses Option+Tab (both directions).
  const option = browserName === "webkit" && process.platform === "darwin" ? "Alt+" : "";
  const previous = option + "Shift+Tab";
  const next = option + "Tab";

  await trigger.press("Enter");
  await expect(close).toBeFocused();
  for (const target of [settings, orders, suppliers, replenishment, forecasts, salesHistory, inventory, overview, home, close]) {
    await page.keyboard.press(previous);
    await expect(target).toBeFocused();
  }
  for (const target of [home, overview, inventory, salesHistory, forecasts, replenishment, suppliers, orders, settings, close]) {
    await page.keyboard.press(next);
    await expect(target).toBeFocused();
  }
  await page.keyboard.press("Escape");
  await expect(drawer).toBeHidden();
  await expect(trigger).toBeFocused();

  await trigger.press("Enter");
  for (const target of [settings, orders, suppliers, replenishment, forecasts, salesHistory, inventory, overview]) {
    await page.keyboard.press(previous);
    await expect(target).toBeFocused();
  }
  await overview.press("Enter");
  await expect(drawer).toBeHidden();
  await expect(page.getByRole("main")).toBeFocused();
  await trigger.press("Enter");
  await expect(drawer).toBeVisible();

  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(drawer).toBeHidden();
  await expect(button(page, "Expand sidebar")).toBeFocused();
  await expect(page.locator("#sidebar")).toHaveCSS("width", "68px");
});

test("proxy persists rotated cookies on a direct dashboard request", async ({ page, account }) => {
  // Ask the provider for a short-lived session outside the login action.
  const client = createServerClient(authOrigin, testKey, {
    cookies: {
      getAll: () => [],
      setAll: async (changes) => {
        await page.context().addCookies(changes.map(({ name, value }) => ({
          name, value, url: siteOrigin,
        })));
      },
    },
  });
  const { error } = await client.auth.signInWithPassword({
    email: account.email, password: account.password,
  });
  expect(error).toBeNull();
  expect(account.refreshes).toBe(0);
  await page.goto("/dashboard");
  await expect(button(page, "Account menu")).toBeVisible();
  expect(account.refreshes).toBe(1);
  await page.reload();
  await expect(button(page, "Account menu")).toBeVisible();
  expect(account.refreshes).toBe(1);
});

test("password visibility, validation and safe login errors", async ({ page, account }) => {
  await page.goto("/register");
  await page.getByLabel("Email").fill(account.email);
  const password = page.locator('input[name="password"]');
  await password.fill("Example1!");
  await button(page, "Show password").click();
  await expect(password).toHaveAttribute("type", "text");
  await button(page, "Hide password").click();
  await expect(password).toHaveAttribute("type", "password");
  await page.locator('input[name="confirmPassword"]').fill("Different1!");
  await button(page, "Create account").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Passwords do not match");
  expect(account.callback).toBe("");
  await page.goto("/login");
  await page.getByLabel("Email").fill(account.email);
  await password.fill("Incorrect1!");
  await button(page, "Sign in").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Incorrect email or password");
  await expect(page.getByLabel("Email")).toHaveValue(account.email);
});

test("a legacy PKCE reset code without its verifier cannot create a session", async ({ page, account }) => {
  account.legacyRecoveryTemplate = true;
  await page.goto("/forgot-password");
  await page.getByLabel("Email").fill(account.email);
  await button(page, "Send reset link").click();
  await expect(page.getByRole("status").filter({ hasText: /email/i })).toBeVisible();
  await page.context().clearCookies();
  await page.goto(account.callback);
  await expect(page).toHaveURL("/login?error=callback");
  await expect(page.getByRole("main").getByRole("alert")).toContainText("invalid or expired");
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login(\?|$)/);
});

test("dashboard command palette uses implemented destinations at 320px", async ({ page, account }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await signIn(page, account);
  await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBe(320);
  const launcher = button(page, "Open command palette");
  await launcher.press("Enter");
  const palette = page.getByRole("dialog", { name: "Command palette" });
  const query = palette.getByRole("combobox");
  await expect(palette.getByRole("option", { name: /Sales Analytics|Model Lab|Alerts|Datasets/ })).toHaveCount(0);
  await expect(palette.getByRole("option", { name: "Settings" })).toBeVisible();
  await query.fill("Sales Analytics");
  await query.press("Enter");
  await expect(page).toHaveURL("/dashboard");
  await query.press("Escape");
  await expect(launcher).toBeFocused();
  await page.keyboard.press("Control+k");
  await query.fill("public");
  await expect(palette.getByRole("status")).toHaveText("No destinations match your search.");
  await query.fill("home");
  await query.press("Enter");
  await expect(page).toHaveURL("/");
});

test("verification resend enforces cooldown, handles rate limits and replaces the PKCE link", async ({ page, account }) => {
  await page.goto("/register");
  await page.getByLabel("Email").fill(account.email);
  await page.locator('input[name="password"]').fill(account.password);
  await page.getByLabel("Confirm password").fill(account.password);
  await button(page, "Create account").click();
  await expect(page).toHaveURL("/verify-email");
  const oldLink = account.callback;
  const cooldown = page.getByRole("button", { name: /Resend in/ });
  await expect(cooldown).toBeDisabled();
  // Exercise the server guard even if a caller removes the disabled attribute.
  await cooldown.evaluate((element: HTMLButtonElement) => {
    element.disabled = false;
    element.click();
  });
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Wait before requesting");
  expect(account.resends).toBe(0);
  await page.goto("/auth/callback?code=invalid");
  await expect(page).toHaveURL("/verify-email?error=expired");
  await expect(page.getByRole("main").getByRole("alert")).toContainText("invalid or expired");
  await page.context().clearCookies({ name: "stockpilot_email_retry" });
  await page.reload();
  await expect(page.getByLabel("Email")).toHaveValue(account.email);
  account.resendRateLimited = true;
  await button(page, "Resend verification email").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Too many attempts");
  await expect(page.getByRole("button", { name: /Resend in/ })).toBeDisabled();
  await page.context().clearCookies({ name: "stockpilot_email_retry" });
  account.resendRateLimited = false;
  await page.reload();
  await button(page, "Resend verification email").click();
  await expect.poll(() => account.resends).toBe(2);
  await expect(page.getByText(/If verification is needed, check your inbox for a confirmation link/)).toBeVisible();
  expect(account.callback).not.toBe(oldLink);
  await page.goto(account.callback);
  await expect(page).toHaveURL("/dashboard");
});

test("Google OAuth uses PKCE, retains sessions and handles disabled and canceled sign-in", async ({ page, account }) => {
  account.googleEnabled = false;
  await page.goto("/login");
  await button(page, "Continue with Google").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Google sign-in is unavailable");
  account.googleEnabled = true;
  account.cancelOAuth = true;
  await button(page, "Continue with Google").click();
  await expect(page).toHaveURL("/login?error=oauth-cancelled");
  await expect(page.getByRole("main").getByRole("alert")).toContainText("canceled");
  account.cancelOAuth = false;
  await button(page, "Continue with Google").click();
  await expect(page).toHaveURL("/dashboard");
  await page.reload();
  await expect(button(page, "Account menu")).toBeVisible();
  await page.goto("/register");
  await expect(page).toHaveURL("/dashboard");
  await button(page, "Account menu").click();
  await button(page, "Sign out").click();
  await expect(page).toHaveURL("/login");
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login/);
});

test("signup fails safely for malformed email, auto-confirmation and duplicate accounts", async ({ page, account }) => {
  await page.goto("/register");
  await page.getByLabel("Email").fill("not-an-email");
  await page.locator('input[name="password"]').fill(account.password);
  await page.getByLabel("Confirm password").fill(account.password);
  await button(page, "Create account").click();
  expect(account.signups).toBe(0);
  expect(await page.getByLabel("Email").evaluate((el: HTMLInputElement) => el.validity.valid)).toBe(false);
  await page.getByLabel("Email").fill("someone@example");
  await button(page, "Create account").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Enter a valid email");
  await page.getByLabel("Email").fill(account.email);
  account.autoConfirm = true;
  await page.locator('input[name="password"]').fill(account.password);
  await page.getByLabel("Confirm password").fill(account.password);
  await button(page, "Create account").click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Email verification is unavailable");
  expect(account.signups).toBe(0);
  account.autoConfirm = false;
  account.signupError = "user_already_exists";
  await page.locator('input[name="password"]').fill(account.password);
  await page.getByLabel("Confirm password").fill(account.password);
  await button(page, "Create account").click();
  await expect(page).toHaveURL("/verify-email");
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
});

test("an unconfirmed identity cannot use a previously established session", async ({ page, account }) => {
  await signIn(page, account);
  account.unconfirm();
  await page.goto("/dashboard");
  await expect(page).toHaveURL("/login?error=auth");
  const response = await page.request.get("/api/inventory/workspace");
  expect(response.status()).toBe(401);
  expect(response.headers()["cache-control"]).toContain("no-store");
});

test("auth screens fit mobile, tablet and desktop and expose accessible controls", async ({ page, account }) => {
  expect(account.googleEnabled).toBe(true);
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const path of ["/login", "/register", "/verify-email", "/forgot-password", "/reset-password"]) {
    await page.goto(path);
    for (const theme of ["Dark", "Light"]) {
      await page.getByRole("radio", { name: theme, exact: true }).press("Space");
      await expect(page.locator("html")).toHaveClass(new RegExp(theme.toLowerCase()));
      for (const width of [320, 768, 1440]) {
        await page.setViewportSize({ width, height: 900 });
        await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBeLessThanOrEqual(width);
      }
    }
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    if (path !== "/reset-password") {
      await page.getByLabel("Email").focus();
      await expect(page.getByLabel("Email")).toBeFocused();
    }
  }
});

test("Settings protects account details, persists appearance and supports reset and sign-out at 320px", async ({ page, account }) => {
  await page.goto("/dashboard/settings");
  await expect(page).toHaveURL(/\/login/);
  await page.route("**/api/inventory/workspace", route => route.fulfill({ status: 503, json: { detail: "Workspace unavailable" } }));
  await signIn(page, account);
  await page.keyboard.press("Control+k");
  const query = page.getByRole("combobox", { name: "Find a destination" });
  await query.fill("settings");
  await query.press("Enter");
  await expect(page).toHaveURL("/dashboard/settings");
  const main = page.getByRole("main");
  await expect(main.getByRole("heading", { level: 1 })).toHaveText("Settings");
  await expect(main.getByText(account.email, { exact: true })).toBeVisible();
  await expect(main.getByRole("alert")).toContainText("Workspace unavailable");
  await page.setViewportSize({ width: 320, height: 760 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await main.getByRole("radio", { name: "Light" }).press("Space");
  await page.reload();
  await expect(main.getByRole("radio", { name: "Light" })).toBeChecked();
  await expect(page.locator("header").getByRole("radio", { name: "Light" })).toBeChecked();
  await main.getByRole("radio", { name: "Light" }).press("ArrowRight");
  await expect(page.locator("html")).toHaveClass(/dark/);
  await button(page, "Send reset link").press("Enter");
  await expect(main.getByRole("status")).toContainText("check your email");
  expect(account.callback.startsWith(siteOrigin + "/auth/recovery?")).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await main.getByRole("button", { name: "Sign out" }).press("Enter");
  await expect(page).toHaveURL("/login");
  await page.goto("/dashboard/settings");
  await expect(page).toHaveURL(/\/login/);
});
