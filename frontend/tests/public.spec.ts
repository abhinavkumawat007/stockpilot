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
      if (path === "/") {
        await expect(page.locator(".hero-toggle")).toBeHidden();
        for (const selector of ["h1", ".inventory-art", ".parcel-float", ".hero-actions a"]) {
          const element = page.locator(`.hero ${selector}`).first();
          await expect(element).toBeVisible();
          await expect(element).toHaveCSS("opacity", "1");
        }
        await page.getByRole("link", { name: "Get started" }).click();
        await expect(page).toHaveURL("/register");
      }
    }
  });
});

test("hero motion follows the pointer, pause control and viewport", async ({ page }) => {
  await page.setViewportSize({ width: 981, height: 800 });
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/");
  const drawing = page.locator(".parcel-drawing");
  const parcel = page.locator(".parcel-float");
  const pause = page.getByRole("button", { name: "Pause illustration motion" });
  await expect(parcel).toHaveCSS("animation-play-state", "running");
  const delays = await page.locator(".hero-copy :is(.eyebrow, h1, .intro, .button)").evaluateAll(
    (items) => items.map((item) => parseFloat(getComputedStyle(item).animationDelay)),
  );
  expect(delays).toHaveLength(5);
  expect(delays.every((delay, i) => i === 0 || delay > delays[i - 1])).toBe(true);
  await page.mouse.move(980, 240);
  await expect(drawing).not.toHaveCSS("transform", "none");
  await drawing.evaluate((element) => Promise.all(element.getAnimations().map((a) => a.finished)));
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(981);
  await pause.click();
  await expect(parcel).toHaveCSS("animation-play-state", "paused");
  await expect(drawing).toHaveCSS("transform", "none");
  await page.getByRole("button", { name: "Resume illustration motion" }).press("Enter");
  await expect(parcel).toHaveCSS("animation-play-state", "running");
  await page.locator("footer").scrollIntoViewIfNeeded();
  await expect(parcel).toHaveCSS("animation-play-state", "paused");
  await page.getByRole("link", { name: "Back to top" }).click();
  await expect(parcel).toHaveCSS("animation-play-state", "running");
});

test("the hero responds to a live reduced-motion change", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/");
  const parcel = page.locator(".parcel-float");
  await expect(parcel).toHaveCSS("animation-name", /hero-float/);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(parcel).toHaveCSS("animation-name", "none");
  await expect.poll(() => page.locator(".hero").evaluate(
    (hero) => hero.getAnimations({ subtree: true }).length,
  )).toBe(0);
  await expect(page.locator(".hero h1")).toHaveCSS("opacity", "1");
});

test.describe("touch hero", () => {
  test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });

  test("the drawing stays still after the entrance and the workflow link works", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("radio", { name: "Dark" })).toBeChecked();
    const drawing = page.locator(".parcel-drawing");
    await expect.poll(() => drawing.evaluate(
      (element) => element.getAnimations({ subtree: true }).length,
    )).toBe(0);
    await page.mouse.move(355, 415);
    await expect(drawing).toHaveCSS("transform", "none");
    await page.locator(".hero").getByRole("link", { name: "How it works" }).tap();
    await expect(page.locator("#how-it-works")).toBeInViewport();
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
