import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";

test("dark default, keyboard selection, persistence and system updates", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" || /hydrat/i.test(message.text())) errors.push(message.text());
  });
  await page.addInitScript(() => {
    requestAnimationFrame(function sampleCanvas() {
      if (!document.body) return void requestAnimationFrame(sampleCanvas);
      performance.mark("first-canvas", { detail: getComputedStyle(document.body).backgroundColor });
    });
  });
  const firstCanvas = () => page.evaluate(() =>
    (performance.getEntriesByName("first-canvas")[0] as PerformanceMark | undefined)?.detail,
  );
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  const root = page.locator("html");
  const dark = page.getByRole("radio", { name: "Dark" });
  await expect(dark).toBeChecked();
  await expect(root).toHaveClass(/\bdark\b/);
  const darkCanvas = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  await expect.poll(firstCanvas).toBe(darkCanvas);
  await dark.focus();
  await page.keyboard.press("ArrowLeft");
  await expect(root).toHaveClass(/\blight\b/);
  const lightCanvas = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(lightCanvas).not.toBe(darkCanvas);
  await page.emulateMedia({ colorScheme: "dark" });
  await page.reload();
  await expect(page.getByRole("radio", { name: "Light" })).toBeChecked();
  await expect.poll(firstCanvas).toBe(lightCanvas);
  await page.keyboard.press("Tab");
  await dark.focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("radio", { name: "System" })).toBeChecked();
  await expect(root).toHaveClass(/\bdark\b/);
  await page.emulateMedia({ colorScheme: "light" });
  await expect(root).toHaveClass(/\blight\b/);
  await page.reload();
  await expect(page.getByRole("radio", { name: "System" })).toBeChecked();
  await expect.poll(firstCanvas).toBe(lightCanvas);
  expect(errors).toEqual([]);
});

for (const width of [320, 375, 390, 768, 1024, 1440, 1920]) {
  test(`public pages fit ${width}px with reduced motion`, async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    for (const path of ["/", "/login", "/register", "/forgot-password", "/reset-password"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      for (const theme of ["Dark", "Light"]) {
        await page.getByRole("radio", { name: theme, exact: true }).press("Space");
        await expect(page.locator("html")).toHaveClass(new RegExp(theme.toLowerCase()));
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      }
      if (path === "/") {
        await expect(page.getByRole("link", { name: "Get started" })).toHaveAttribute("href", "/register");
        await expect(page.getByRole("link", { name: "Get started" })).toHaveCSS("transition-duration", "0s");
        await expect(page.getByRole("link", { name: "Sign in" }).last()).toHaveAttribute("href", "/login");
      }
    }
  });
}

test("anonymous dashboard and nested paths require login", async ({ page }) => {
  for (const path of ["/dashboard", "/dashboard/inventory"]) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/login(\?|$)/);
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Account menu" })).toHaveCount(0);
  }
});

test("incomplete callback never follows an external destination", async ({ request }) => {
  const response = await request.get("/auth/callback?next=//example.test", { maxRedirects: 0 });
  expect(response.status()).toBe(303);
  const location = new URL(response.headers().location, response.url());
  expect(location.origin).toBe(new URL(response.url()).origin);
  expect(location.pathname).toBe("/login");
  expect(location.searchParams.get("error")).toBe("callback");
});

test("the development showcase is unavailable and excluded from production assets", async ({ request }) => {
  const response = await request.get("/dev/components", { maxRedirects: 0 });
  expect(response.status()).toBe(404);
  expect(await response.text()).not.toContain("Component library");

  const assets = join(__dirname, "../.next/static");
  const chunks = readdirSync(assets, { recursive: true, encoding: "utf8" })
    .filter((file) => /\.(js|css)$/.test(file));
  expect(chunks.length).toBeGreaterThan(0);
  const leaks = chunks.filter((file) =>
    /All examples use sample data|preview-bars|Motion Lab|lab-steps|Chart Lab|Demand forecast example|chart-lab-advanced|echart-plot|_echarts_instance_|Data Table Lab|data-table-shell|getToggleAllPageRowsSelectedHandler|Interactive Controls Lab|interactive-lab-grid|Sample resets completed/.test(readFileSync(join(assets, file), "utf8")),
  );
  expect(leaks).toEqual([]);
});

test.describe("server-rendered entrances", () => {
  test.use({ javaScriptEnabled: false });
  test("the home and sign-in content stays readable without client scripts", async ({ page }) => {
    for (const [path, selector] of [["/", ".hero-copy"], ["/login", ".auth-card"]]) {
      await page.goto(path);
      const content = page.locator(selector);
      await expect(content.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(content).toHaveCSS("opacity", "1");
      await expect(content).toHaveCSS("visibility", "visible");
    }
  });
});

test("landing navigation reaches each section and keeps planned capabilities read-only", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("Know what sells. Before it sells.");
  const navigation = page.getByRole("banner").getByRole("navigation", { name: "Product" });
  for (const target of ["#problem", "#how-it-works", "#capabilities"]) {
    await navigation.locator(`a[href="${target}"]`).click();
    await expect(page).toHaveURL(`/${target}`);
    await expect(page.locator(target)).toBeInViewport();
  }
  await expect(page.locator("#capabilities")).toContainText(/planned|roadmap|in development/i);
  await expect(page.locator("#capabilities a, #capabilities button")).toHaveCount(0);
  await page.getByRole("contentinfo").getByRole("link", { name: "Back to top" }).click();
  await expect(page).toHaveURL("/#top");
  await expect(page.getByRole("banner")).toBeInViewport();
});

test("mobile landing menu handles keyboard dismissal and closes after selection", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await expect(page.getByRole("radio", { name: "Dark" })).toBeChecked();
  const menu = page.locator("header summary");
  const link = page.locator('header details a[href="#how-it-works"]');
  await menu.press("Enter");
  await expect(link).toBeVisible();
  await link.press("Escape");
  await expect(link).toBeHidden();
  await expect(menu).toBeFocused();
  await menu.press("Space");
  await link.press("Enter");
  await expect(page).toHaveURL("/#how-it-works");
  await expect(page.locator("#how-it-works")).toBeInViewport();
  await expect(link).toBeHidden();
});

test("landing account links lead to registration and sign-in", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Get started" }).click();
  await expect(page).toHaveURL("/register");
  await expect(page.getByRole("heading", { name: "Create your account" })).toBeVisible();
  await page.goto("/");
  await page.getByRole("banner").getByRole("link", { name: "Sign in" }).click();
  await expect(page).toHaveURL("/login");
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
});
