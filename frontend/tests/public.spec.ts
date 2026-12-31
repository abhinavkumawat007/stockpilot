import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Locator } from "@playwright/test";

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

test("anonymous dashboard and catalog requests require login", async ({ page, request }) => {
  for (const path of ["/dashboard", "/dashboard/inventory", "/dashboard/suppliers", "/dashboard/purchase-orders", "/dashboard/sales", "/dashboard/forecasts", "/dashboard/replenishment", "/dashboard/settings"]) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/login(\?|$)/);
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Account menu" })).toHaveCount(0);
  }
  const catalog = await request.get("/api/inventory/products", { maxRedirects: 0 });
  if (catalog.status() === 503) expect(await catalog.json()).toEqual({ detail: "Sign-in is not configured." });
  else expect(catalog.status()).toBe(401);
  expect(catalog.headers()["cache-control"]).toContain("private, no-store");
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
  for (const path of ["/dev/components", "/dev/components?lab=dashboard"]) {
    const response = await request.get(path, { maxRedirects: 0 });
    expect(response.status()).toBe(404);
    expect(await response.text()).not.toMatch(/Component library|Dashboard Lab|LED workshop strip/);
  }

  const assets = join(__dirname, "../.next/static");
  const chunks = readdirSync(assets, { recursive: true, encoding: "utf8" })
    .filter((file) => /\.(js|css)$/.test(file));
  expect(chunks.length).toBeGreaterThan(0);
  const leaks = chunks.filter((file) =>
    /All examples use sample data|preview-bars|Motion Lab|lab-steps|Chart Lab|Demand forecast example|chart-lab-advanced|Product ranking example|North led the sample locations|Data Table Lab|Interactive Controls Lab|interactive-lab-grid|Sample resets completed|Dashboard Lab|dashboard-lab|lab-suggestions|LED workshop strip|Sample sales dates|October KPI snapshot|118460/.test(readFileSync(join(assets, file), "utf8")),
  );
  expect(leaks).toEqual([]);
  const labFiles = chunks.filter((file) =>
    /Demand preview|Illustrative forecast generated|lab-demand-filters|Health and risk sample|sample-stock-|Illustrative assessment fixture|Replenishment preview|Sample movement type|DEMO-RCV-1042|SP-LT-104/.test(readFileSync(join(assets, file), "utf8")),
  );
  expect(labFiles).toEqual([]);
});

async function expectStaticWorkflow(workflow: Locator) {
  await expect(workflow).not.toHaveAttribute("data-stage");
  await expect(workflow.locator(".planning-diagram svg")).toBeVisible();
  await expect(workflow.locator("li h3")).toHaveText([
    "Check availability", "Estimate demand", "Plan the next order",
  ]);
  const descriptions = workflow.locator("li p");
  await expect(descriptions).toHaveCount(3);
  for (const description of await descriptions.all()) {
    await expect(description).toBeVisible();
    await expect(description).toHaveCSS("opacity", "1");
  }
}

test.describe("server-rendered entrances", () => {
  test.use({ javaScriptEnabled: false });
  test("roadmap, account access and footer links work without JavaScript", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/#capabilities");
    await expect(page.locator("#capabilities")).toBeInViewport();
    await expect(page.locator("#capabilities dd svg")).toHaveCount(4);
    await expect(page.locator(".rack-art")).toHaveCSS("opacity", "1");
    await expect(page.locator(".parcel-conveyor")).toBeVisible();
    await page.locator(".account-access").getByRole("link", { name: "Try demo" }).press("Enter");
    await expect(page).toHaveURL("/#demo");
    await expect(page.locator("#demo")).toBeInViewport();
    await page.getByRole("contentinfo").getByRole("link", { name: "Sign in" }).press("Enter");
    await expect(page).toHaveURL("/login");
  });

  test("the workflow anchor and all explanations work without JavaScript", async ({ page }) => {
    await page.goto("/");
    await page.locator(".hero").getByRole("link", { name: "How it works" }).click();
    await expect(page).toHaveURL("/#how-it-works");
    const workflow = page.locator("#how-it-works");
    await expect(workflow).toBeInViewport();
    await expectStaticWorkflow(workflow);
    await expect(page.getByRole("button", { name: "Story motion" })).toBeHidden();
  });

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

test("the workflow follows the initial and live system motion preference", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/#how-it-works");
  await expect(page.getByRole("radio", { name: "Dark" })).toBeChecked();
  const workflow = page.locator("#how-it-works");
  const toggle = page.getByRole("button", { name: "Story motion" });
  await expectStaticWorkflow(workflow);
  await expect(toggle).toBeHidden();
  await expect(page.locator(".account-stripes")).toHaveCSS("opacity", "1");
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await expect(workflow).toHaveAttribute("data-stage", /^[123]$/);
  await expect(page.locator(".rack-art")).not.toHaveCSS("opacity", "1");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expectStaticWorkflow(workflow);
  await expect(page.locator(".rack-art")).toHaveCSS("opacity", "1");
  await expect(page.locator(".account-stripes")).toHaveCSS("opacity", "1");
  await expect(toggle).toBeHidden();
});

test("keyboard users can turn story motion off and on", async ({ page }) => {
  await page.goto("/#how-it-works");
  const toggle = page.getByRole("button", { name: "Story motion" });
  const workflow = page.locator("#how-it-works");
  await expect(workflow).toHaveAttribute("data-stage", /^[123]$/);
  await expect(toggle).toHaveAttribute("aria-pressed", "true");
  await toggle.press("Space");
  await expect(toggle).toHaveAttribute("aria-pressed", "false");
  await expectStaticWorkflow(workflow);
  await expect(page.locator(".scenario-art")).toHaveCSS("opacity", "1");
  await expect(page.locator(".account-stripes")).toHaveCSS("opacity", "1");
  await expect(toggle).toBeFocused();
  await toggle.press("Enter");
  await expect(toggle).toHaveAttribute("aria-pressed", "true");
  await expect(workflow).toHaveAttribute("data-stage", /^[123]$/);
});

test("scrolling in either direction synchronizes the workflow text, planes and connections", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/#how-it-works");
  const workflow = page.locator("#how-it-works");
  await expect(workflow).toBeInViewport();
  await expect(workflow).toHaveAttribute("data-stage", "1");
  await expect(workflow.locator("figure")).toHaveCSS("position", "sticky");
  for (const step of [1, 2, 3, 2, 1]) {
    const heading = workflow.locator("h3").nth(step - 1);
    await heading.evaluate((el) => window.scrollBy(0, el.getBoundingClientRect().top - innerHeight * .45));
    await expect(workflow).toHaveAttribute("data-stage", String(step));
    await expect(workflow.locator(`[data-layer="${step}"] .layer-note`)).toHaveCSS("opacity", "1");
    await expect(heading).toHaveCSS("--level", "1");
    await expect.poll(() => workflow.locator(".layer-connections path").last().evaluate(
      (el) => parseFloat(getComputedStyle(el).strokeDashoffset),
    )).toBe(step === 3 ? 0 : 1);
  }
});

test("the workflow releases desktop positioning and restores it across breakpoints", async ({ page }) => {
  await page.goto("/#how-it-works");
  const figure = page.locator(".planning-diagram");
  await expect(figure).toHaveCSS("position", "sticky");
  for (const width of [768, 390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(figure).toHaveCSS("position", width === 1440 ? "sticky" : "relative");
    await figure.evaluate((el) => el.scrollIntoView({ block: "center" }));
    await expect(figure).toBeInViewport();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
});

test("leaving home clears the workflow and Back restores its scroll position", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const workflow = page.locator("#how-it-works");
  await expect(workflow).not.toHaveAttribute("data-stage");
  await workflow.locator("h3").nth(1).evaluate((el) => el.scrollIntoView({ block: "center" }));
  await expect(workflow).toHaveAttribute("data-stage", "2");
  const previous = await workflow.elementHandle();
  const y = await page.evaluate(() => scrollY);
  // Activate the actual account link without Playwright scrolling it into view first.
  await page.locator('.account-access a[href="/register"]').evaluate((el: HTMLAnchorElement) => el.click());
  await expect(page).toHaveURL("/register");
  await expect.poll(() => previous.evaluate((el) => el.hasAttribute("data-stage"))).toBe(false);
  await page.goBack();
  await expect(workflow).toHaveAttribute("data-stage", "2");
  await expect.poll(() => page.evaluate(() => scrollY)).toBeCloseTo(y, 0);
});

test("home exposes crawlable metadata and keyboard skip navigation", async ({ page, request, browserName }) => {
  const html = await (await request.get("/")).text();
  expect(html).toContain("StockPilot | Inventory and demand planning");
  expect(html).toContain('property="og:type" content="website"');
  expect(html).toContain('property="og:description"');
  expect(html).not.toContain('name="robots" content="noindex');
  expect(html).toContain("What-if scenario planning");
  await page.goto("/");
  await expect(page.locator('link[rel="icon"]')).toHaveAttribute("href", /\/icon\.svg/);
  await page.keyboard.press(browserName === "webkit" && process.platform === "darwin" ? "Alt+Tab" : "Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  for (const path of ["/login", "/register", "/forgot-password", "/reset-password"]) {
    const reply = await request.get(path, { headers: { "User-Agent": "Googlebot" } });
    expect(await reply.text()).toContain('name="robots" content="noindex, follow"');
  }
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

test("landing navigation reaches each section and keeps capability illustrations read-only", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveAccessibleName("Know what sells. Before it sells.");
  const navigation = page.getByRole("banner").getByRole("navigation", { name: "Product" });
  for (const target of ["#problem", "#how-it-works", "#demo", "#capabilities"]) {
    await navigation.locator(`a[href="${target}"]`).click();
    await expect(page).toHaveURL(`/${target}`);
    await expect(page.locator(target)).toBeInViewport();
  }
  await expect(page.locator("#capabilities")).toContainText("Your workspace uses your own records.");
  await expect(page.locator("#capabilities")).not.toContainText(/planned|roadmap|in development/i);
  await expect(page.locator("#capabilities dt")).toHaveText([
    "Inventory intelligence", "Demand forecasting", "Intelligent reorder suggestions", "What-if scenario planning",
  ]);
  await expect(page.locator("#capabilities dd svg[aria-hidden=true]")).toHaveCount(4);
  await expect(page.locator("#capabilities a, #capabilities button")).toHaveCount(0);
  await page.getByRole("contentinfo").getByRole("link", { name: "Back to top" }).click();
  await expect(page).toHaveURL("/#top");
  await expect(page.getByRole("banner")).toBeInViewport();
});

test("the inventory and scenario drawings leave every line of copy unobstructed", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/#capabilities");
  await page.evaluate(() => document.fonts.ready);
  for (const width of [1440, 1101, 320]) {
    await page.setViewportSize({ width, height: 850 });
    const panels = page.locator("#capabilities dl > :is(:first-child, :last-child)");
    for (const panel of await panels.all()) {
      await panel.evaluate((el) => el.scrollIntoView({ block: "center" }));
      const covered = await panel.evaluate((el) => {
        const range = document.createRange();
        return [...el.querySelectorAll("dt, dd")].some((copy) => {
          range.selectNodeContents(copy.firstChild!);
          return [...range.getClientRects()].some((line) =>
            document.elementFromPoint(line.right - 2, line.top + line.height / 2)?.closest("svg"));
        });
      });
      expect(covered).toBe(false);
    }
  }
});

test("the closing links support keyboard access and return to the same demo scenario", async ({ page, browserName }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.goto("/#demo");
  const lead = page.getByRole("slider", { name: "Supplier lead time" });
  await expect(lead).toBeEnabled();
  await lead.press("End");
  const closing = page.locator(".account-access");
  // macOS WebKit uses Option+Tab to include links in keyboard navigation.
  const nextLink = browserName === "webkit" && process.platform === "darwin" ? "Alt+Tab" : "Tab";
  await closing.getByRole("link", { name: "Create account" }).focus();
  await page.keyboard.press(nextLink);
  await expect(closing.getByRole("link", { name: "Sign in" })).toBeFocused();
  await page.keyboard.press(nextLink);
  const demo = closing.getByRole("link", { name: "Try demo" });
  await expect(demo).toBeFocused();
  await expect(demo).toHaveCSS("outline-style", "solid");
  await page.keyboard.press("Enter");
  await expect(page.locator("#demo")).toBeInViewport();
  await expect(lead).toHaveValue("14");
  const footer = page.getByRole("contentinfo");
  for (const id of ["problem", "how-it-works", "demo", "capabilities", "top"]) {
    await footer.locator(`a[href="#${id}"]`).press("Enter");
    await expect(page).toHaveURL(`/#${id}`);
    await expect(page.locator(id === "top" ? ".site-header" : `#${id}`)).toBeInViewport();
  }
});

test("the closing CTA and footer open existing account routes", async ({ page }) => {
  for (const area of [".account-access", ".site-footer"]) {
    for (const [name, path] of [["Create account", "/register"], ["Sign in", "/login"]]) {
      await page.goto("/#capabilities");
      await page.locator(area).getByRole("link", { name }).click();
      await expect(page).toHaveURL(path);
    }
  }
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

test("public product tour is read-only, keyboard accessible and isolated", async ({ page, baseURL }) => {
  const unexpected: string[] = [];
  let onTour = false;
  page.on("request", request => {
    const url = new URL(request.url());
    if (request.method() !== "GET" || url.pathname.startsWith("/api/") || url.pathname.startsWith("/dashboard") ||
        url.pathname.startsWith("/auth/") || url.origin !== baseURL) unexpected.push(url.pathname);
  });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 920 });
  await page.goto("/");
  const tour = page.getByRole("banner").getByRole("link", { name: "Product tour" });
  await expect(tour).toHaveAttribute("href", "/demo");
  await expect(page.locator("#demo").getByRole("link", { name: /supplier rules/ })).toHaveAttribute("href", "/demo");
  for (const width of [981, 1081, 1151, 1440]) {
    await page.setViewportSize({ width, height: 920 });
    await expect(tour).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
  await tour.press("Enter");
  await expect(page).toHaveURL("/demo");
  page.on("request", request => {
    const url = new URL(request.url());
    if (onTour &&
        !/^\/(demo$|demo-coverage\.png$|_next\/static\/|icon\.svg)/.test(url.pathname)) unexpected.push(url.pathname);
  });
  onTour = true;
  await page.reload();
  await expect(page.getByText(/Read-only · Synthetic data/)).toBeVisible();
  await expect(page.locator("form, input:not([name=appearance]), textarea")).toHaveCount(0);
  const steps = page.getByRole("group", { name: "Tour steps" }).getByRole("button");
  const next = page.getByRole("button", { name: "Next" });
  const values = ["76", "238", "8.5", "108.5", "24", "−138"];
  for (const [i, value] of values.entries()) {
    if (i) await next.press("Enter");
    await expect(steps.nth(i)).toHaveAttribute("aria-pressed", "true");
    await expect(page.locator(".tour-value strong, .tour-comparison strong")).toHaveText(value);
    if (i === 4) await expect(page.locator("dl dd")).toHaveText(["8.5", "19", "24"]);
  }
  await expect(page.locator(".tour-comparison dd")).toHaveText(["−138 units", "−161.6 units"]);
  await expect(page.getByText(/gap grows by 23.6 units/)).toBeVisible();
  await expect(page.locator("main img")).toHaveJSProperty("naturalWidth", 737);
  await page.getByRole("button", { name: "Restart" }).press("Space");
  await expect(steps.first()).toHaveAttribute("aria-pressed", "true");
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({ width, height: 920 });
    for (const theme of ["Dark", "Light"]) {
      await page.getByRole("radio", { name: theme }).press("Space");
      await expect(page.locator("html")).toHaveClass(new RegExp(theme.toLowerCase()));
      for (const i of [0, 4, 5]) {
        await steps.nth(i).press("Space");
        await expect(steps.nth(i)).toBeFocused();
        await expect(page.locator(".tour-value strong, .tour-comparison strong")).toHaveText(values[i]);
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
        if (process.env.CAPTURE_TOUR && ((width === 1440 && i === 5) || (width === 390 && i === 4) || (width === 320 && i === 5))) {
          await page.screenshot({ path: "../test-results/phase102/" + theme + width + ".png", fullPage: true });
        }
      }
    }
  }
  await page.getByRole("button", { name: "Back", exact: true }).press("Enter");
  await expect(steps.nth(4)).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("link", { name: "Open StockPilot" })).toHaveAttribute("href", "/login");
  await expect(page.getByRole("link", { name: "Back to home" })).toHaveAttribute("href", "/");
  expect(unexpected).toEqual([]);
  onTour = false;
  await page.getByRole("link", { name: "Try the sample calculator" }).press("Enter");
  await expect(page).toHaveURL("/#demo");
  await expect(page.getByRole("slider", { name: "Supplier lead time" })).toBeVisible();
  expect(unexpected).toEqual([]);
});

test("public and auth responses include baseline security headers and CSP report-only", async ({ page }) => {
  const home = await page.request.get("/");
  expect(home.status()).toBe(200);
  expect(home.headers()["x-content-type-options"]).toBe("nosniff");
  expect(home.headers()["x-frame-options"]).toBe("DENY");
  expect(home.headers()["referrer-policy"]).toBe("strict-origin-when-cross-origin");
  expect(home.headers()["permissions-policy"]).toContain("camera=()");
  expect(home.headers()["content-security-policy-report-only"]).toContain("frame-ancestors 'none'");
  expect(home.headers()["strict-transport-security"]).toBeUndefined();

  const callback = await page.request.get("/auth/callback", { maxRedirects: 0 });
  expect(callback.headers()["referrer-policy"]).toBe("no-referrer");
  expect(callback.headers()["cache-control"]).toContain("private, no-store");
  expect(callback.headers()["x-content-type-options"]).toBe("nosniff");
});
