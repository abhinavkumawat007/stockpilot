import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";

function demo(page: Page) {
  const section = page.locator("#demo");
  return {
    section,
    plot: section.locator(".echart-plot"),
    inspector: section.getByRole("slider", { name: "Inspect daily demand" }),
    change: section.getByRole("slider", { name: "Expected demand change" }),
    lead: section.getByRole("slider", { name: "Supplier lead time" }),
    reset: section.getByRole("button", { name: "Reset scenario" }),
    toggle: section.getByText("View data table"),
    numbers: section.locator(".animated-number [aria-hidden]"),
  };
}

test("scenario changes synchronize daily values, plot, highlighted days, metrics and reset", async ({ page }) => {
  await page.goto("/#demo");
  const { section, plot, inspector, change, lead, reset, toggle, numbers } = demo(page);
  const lines = plot.locator("svg path[stroke]");
  await expect(lines).toHaveCount(2);
  const history = await lines.first().getAttribute("d");
  const scenario = await lines.last().getAttribute("d");
  const id = await plot.getAttribute("_echarts_instance_");
  await expect(numbers).toHaveText(["100", "28"]);
  await change.fill("17");
  await lead.press("ArrowRight");
  await expect(change).toHaveAttribute("aria-valuetext", "+17%");
  await expect(lead).toHaveValue("8");
  await expect(numbers).toHaveText(["131.04", "59.04"]);
  await expect(section.getByRole("status")).toContainText("59.04 units to cover 131.04 units");
  await expect(lines.first()).toHaveAttribute("d", history!);
  await expect(lines.last()).not.toHaveAttribute("d", scenario!);
  await expect(section.locator("figcaption")).toContainText("Jan 15 – Jan 22");
  await expect.poll(() => section.locator(".demo-horizon").evaluate((band) =>
    band.getBoundingClientRect().width / band.parentElement!.getBoundingClientRect().width)).toBeCloseTo(8 / 28, 3);

  await inspector.press("Home");
  await expect(inspector).toHaveAttribute("aria-valuetext", /Jan 1, 2026, History, 7 units/);
  await inspector.press("End");
  await expect(section.locator(".demo-cursor")).toContainText("19.89 units");
  await inspector.press("Escape");
  await expect(section.locator(".demo-cursor")).toBeHidden();
  // Hover the center of Jan 15. The exact chart midpoint is the boundary between two days.
  const width = await inspector.evaluate((el) => el.clientWidth);
  await inspector.hover({ position: { x: width * 14.5 / 28, y: 30 } });
  await expect(section.locator(".demo-cursor")).toContainText("Jan 15 · 14.04 units");
  await toggle.press("Enter");
  const rows = section.getByRole("table").locator("tbody tr");
  await expect(rows).toHaveCount(28);
  await expect(rows.filter({ hasText: "Lead time" })).toHaveCount(8);
  await expect(rows.nth(13).locator("td")).toHaveText(["History", "15"]);
  await expect(rows.nth(14).locator("td")).toHaveText(["Scenario · Lead time", "14.04"]);
  await reset.press("Enter");
  await expect(numbers).toHaveText(["100", "28"]);
  await expect(change).toHaveValue("0");
  await expect(lead).toHaveValue("7");
  await expect(rows.filter({ hasText: "Lead time" })).toHaveCount(7);
  await toggle.press("Enter");
  await expect(lines.last()).toHaveAttribute("d", scenario!);
  await expect(plot).toHaveAttribute("_echarts_instance_", id!);
});

test("slider endpoints, focus, reduced motion and responsive themes keep one plot", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" });
  await page.goto("/#demo");
  const { section, plot, change, lead, numbers, toggle } = demo(page);
  const line = plot.locator("svg path[stroke]").first();
  await expect(line).toBeVisible();
  const dark = await line.getAttribute("stroke");
  const id = await plot.getAttribute("_echarts_instance_");
  await change.press("Home");
  await lead.press("Home");
  await expect(lead).toHaveCSS("outline-style", "solid");
  expect(await numbers.allTextContents()).toEqual(["18.2", "0"]);
  await expect(section.getByRole("status")).toContainText("No reorder needed");
  await change.press("End");
  await lead.press("End");
  expect(await numbers.allTextContents()).toEqual(["319.5", "247.5"]);
  await expect(section.locator(".animated-number > :not([aria-hidden])")).toHaveText(["319.5", "247.5"]);
  const calculation = section.getByRole("button", { name: "Reorder calculation" });
  await expect(calculation).toBeVisible();
  await lead.press("Tab");
  await expect(calculation).toBeFocused();
  await calculation.press("Enter");
  await expect(section.getByRole("status")).toContainText("319.5 demand + 48 safety stock − 120 on hand");
  await calculation.press("Space");
  await expect(calculation).toHaveAttribute("aria-pressed", "false");
  await calculation.hover();
  await expect(page.getByRole("tooltip")).toContainText("Show reorder calculation");
  await page.keyboard.press("Escape");
  await page.getByRole("radio", { name: "Light" }).press("Space");
  await expect(line).not.toHaveAttribute("stroke", dark!);
  await page.getByRole("radio", { name: "System" }).press("Space");
  await expect(line).toHaveAttribute("stroke", dark!);
  await page.emulateMedia({ colorScheme: "light" });
  await expect(line).not.toHaveAttribute("stroke", dark!);
  for (const width of [1440, 981, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 820 });
    await expect.poll(() => plot.evaluate((el) => el.clientWidth === el.querySelector("svg")?.clientWidth)).toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    const height = await section.evaluate((el) => el.getBoundingClientRect().height);
    await toggle.press("Enter");
    await expect(section.getByRole("table")).toBeVisible();
    expect(await section.evaluate((el) => el.getBoundingClientRect().height)).toBe(height);
    await toggle.press("Enter");
  }
  await expect(plot).toHaveAttribute("_echarts_instance_", id!);
});

test("chart code is deferred, disposed on navigation and absent on fresh account visits", async ({ page }) => {
  const dir = join(__dirname, "../.next/static/chunks");
  const engine = readdirSync(dir).filter((file) =>
    file.endsWith(".js") && readFileSync(join(dir, file), "utf8").includes("_echarts_instance_"));
  expect(engine.length).toBeGreaterThan(0);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" || /hydrat/i.test(message.text())) errors.push(message.text());
  });
  const loaded = () => page.evaluate((files) =>
    performance.getEntriesByType("resource").some(({ name }) => files.some((file) => name.includes(file))), engine);
  for (const route of ["/login", "/register"]) {
    await page.goto(route);
    await expect(page.locator("h1")).toBeVisible();
    expect(await loaded()).toBe(false);
  }
  await page.goto("/");
  const { section, plot, change } = demo(page);
  await expect(change).toBeEnabled();
  await expect(section.locator(".demo-static")).toBeVisible();
  await expect(plot).toHaveCount(0);
  expect(await loaded()).toBe(false);
  await section.evaluate((el) => el.scrollIntoView());
  await expect(plot.locator("svg")).toBeVisible();
  expect(await loaded()).toBe(true);
  const old = await plot.elementHandle();
  await change.press("End");
  await page.locator('.account-access a[href="/register"]').evaluate((el: HTMLAnchorElement) => el.click());
  await expect(page).toHaveURL("/register");
  await expect.poll(() => old.getAttribute("_echarts_instance_")).toBe("");
  await old.dispose();
  await page.goBack();
  await expect(plot.locator("svg")).toHaveCount(1);
  expect(errors).toEqual([]);
});

test.describe("static demand preview", () => {
  test.use({ javaScriptEnabled: false });
  test("the default worked example, plot and table are readable without JavaScript", async ({ page }) => {
    await page.goto("/#demo");
    const { section, change, toggle } = demo(page);
    await expect(section.getByText(/Illustrative data/)).toBeVisible();
    await expect(section.locator(".demo-static")).toBeVisible();
    await expect(section.getByRole("status")).toContainText("Reorder 28 units to cover 100 units");
    await expect(change).toBeDisabled();
    await toggle.press("Enter");
    await expect(section.getByRole("table").locator("tbody tr")).toHaveCount(28);
  });
});
