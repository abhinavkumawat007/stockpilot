import { expect, test as base, type Page } from "@playwright/test";
import { once } from "node:events";
import { createServerClient } from "@supabase/ssr";
import { authOrigin, createProvider, siteOrigin, testKey } from "./provider";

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
        new URL(route.request().url()).origin === siteOrigin ? route.continue() : route.abort(),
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

async function openEmailLink(page: Page, account: Account) {
  await expect(page.getByRole("status").filter({ hasText: /email|inbox/i })).toBeVisible();
  expect(account.callback).toMatch(/^http:\/\/127\.0\.0\.1:3101\/auth\/callback\?code=/);
  await page.goto(account.callback);
}

test("registration requires email confirmation and a matching PKCE verifier", async ({ page, account }) => {
  await page.goto("/register");
  await page.locator('input[name="email"]').fill(account.email);
  await page.locator('input[name="password"]').fill(account.password);
  await page.locator('input[name="confirmPassword"]').fill(account.password);
  await button(page, "Create account").click();
  await openEmailLink(page, account);
  await expect(page).toHaveURL("/dashboard");
  await expect(button(page, "Account menu")).toBeVisible();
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

test("only a recovery session can submit a new password", async ({ page, account }) => {
  await page.goto("/forgot-password");
  await page.locator('input[name="email"]').fill(account.email);
  await button(page, "Send reset link").click();
  await openEmailLink(page, account);
  await expect(page).toHaveURL("/reset-password");
  const changed = "New!" + account.password;
  await page.locator('input[name="password"]').fill(changed);
  await page.locator('input[name="confirmPassword"]').fill(changed);
  await button(page, "Update password").click();
  await expect(page).toHaveURL("/dashboard");
  expect(account.password).toBe(changed);
  await page.context().clearCookies();
  await signIn(page, account);
  await page.goto("/reset-password");
  await expect(page.locator('input[name="password"]')).toHaveCount(0);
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
  await expect(page.getByText("No forecast yet")).toBeVisible();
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
    ["Demand intelligence", "No forecast yet"],
    ["Inventory health", "Unable to load chart"],
    ["Stockout risk", "Risk not assessed"],
    ["Replenishment insights", "No suggestions yet"],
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
  await expect(page.getByText("No forecast yet")).toBeVisible();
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
  await expect(nav.getByRole("link")).toHaveCount(4);
  await button(page, "Collapse sidebar").press("Enter");
  await expect(button(page, "Expand sidebar")).toHaveAttribute("aria-expanded", "false");
  const overview = nav.getByRole("link", { name: "Overview", exact: true });
  await overview.focus();
  await expect(page.getByRole("tooltip")).toHaveText("Overview");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("tooltip")).toBeHidden();
  await nav.locator(".future").filter({ hasText: "Datasets" }).hover();
  await expect(page.getByRole("tooltip")).toHaveText("Datasets (planned)");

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

test("mobile navigation closes on selection and returns focus when widened", async ({ page, account }) => {
  await signIn(page, account);
  await button(page, "Collapse sidebar").click();
  await page.setViewportSize({ width: 320, height: 570 });
  const trigger = button(page, "Open navigation");
  const drawer = page.getByRole("dialog", { name: "Navigation" });
  await trigger.press("Enter");
  await expect(button(page, "Close navigation")).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(drawer.getByRole("link", { name: "Purchase Orders", exact: true })).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(drawer.getByRole("link", { name: "Suppliers", exact: true })).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(drawer.getByRole("link", { name: "Inventory", exact: true })).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  const overview = drawer.getByRole("link", { name: "Overview" });
  await expect(overview).toBeFocused();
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

test("an email code without its verifier cannot create a session", async ({ page, account }) => {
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
  await expect(palette.getByRole("option", { name: "Demand Forecasting Planned" })).toHaveAttribute("aria-disabled", "true");
  await query.fill("Demand Forecasting");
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
