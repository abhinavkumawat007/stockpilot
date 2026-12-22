import { expect, test, type Page } from "@playwright/test";

// Install listeners before interactions so even short CSS exits are observed after unmount.
async function recordMotion(page: Page) {
  await page.evaluate(() => {
    document.addEventListener("animationend", (event) => performance.mark(event.animationName), true);
    document.addEventListener("transitionend", (event) => {
      if (event.target instanceof Element && event.propertyName === "transform") {
        performance.mark(event.target.classList[0] + event.pseudoElement);
      }
    }, true);
  });
  return (name: string) => expect.poll(() =>
    page.evaluate((key) => performance.getEntriesByName(key).length, name),
  ).toBeGreaterThan(0);
}

test.beforeEach(async ({ page }) => {
  await page.goto("/dev/components");
  await expect(page.getByRole("heading", { name: "Component library" })).toBeVisible();
  await expect(page.getByRole("radio", { name: "Dark" })).toBeChecked();
});

test("Dashboard Lab labels its sample snapshot and scopes sales dates to demand", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.getByRole("link", { name: "Open Dashboard Lab" }).press("Enter");
  await expect(page.getByText("Illustrative data only")).toBeVisible();
  const demand = page.getByRole("article", { name: "Demand intelligence" });
  const risk = page.getByRole("article", { name: "Stockout risk" });
  await expect(demand.locator(".echart-plot svg")).toBeVisible();
  await expect(demand.locator("dt").getByText("Recorded sales", { exact: true })).toBeVisible();
  await expect(demand.getByText("4,113 units")).toBeVisible();
  await expect(demand.getByText("29 of 30 days covered")).toBeVisible();
  await expect(page.locator(".health-legend dd > span:first-child")).toHaveText(["216", "26", "6", "0"]);
  await page.getByRole("radio", { name: "Light" }).press("Space");
  for (const width of [1440, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 760 });
    await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBe(width);
    const plot = risk.locator(".echart-plot");
    await expect.poll(() => plot.evaluate((el) => el.querySelector("svg")?.clientWidth === el.clientWidth)).toBe(true);
    for (const name of ["Lighting", "Parts", "Tools", "Safety", "Storage"]) {
      await expect(plot.getByText(name, { exact: true })).toBeVisible();
    }
  }
  const dates = page.getByRole("button", { name: "Sales dates" });
  await dates.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Sample sales dates" });
  await dialog.getByRole("button", { name: "7 days" }).press("Enter");
  await dialog.getByRole("button", { name: "Apply dates" }).press("Enter");
  await expect(dates).toBeFocused();
  await demand.getByText("View data table").press("Enter");
  await expect(demand.getByRole("row")).toHaveCount(8);
  await expect(demand.getByRole("rowheader").first()).toHaveText("Nov 24, 2026");
  await expect(page.getByRole("article", { name: "Products", exact: true })).toContainText("248");
  await dates.press("Enter");
  await dialog.getByLabel("Start date").fill("2026-12-01");
  await expect(dialog.getByRole("button", { name: "Apply dates" })).toBeDisabled();
  await dialog.getByLabel("End date").fill("2026-12-02");
  await dialog.getByRole("button", { name: "Apply dates" }).press("Enter");
  await expect(demand.getByText("No sample sales in this range")).toBeVisible();
  await expect(risk.locator(".echart-plot svg")).toBeVisible();
});

test("Operations panels disclose evidence and filter signed movements at 320px", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.setViewportSize({ width: 320, height: 780 });
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "light" });
  await page.goto("/dev/components?lab=dashboard");
  const replenishment = page.getByRole("article", { name: "Replenishment insights" });
  const activity = page.getByRole("article", { name: "Recent inventory activity" });
  const preview = replenishment.getByLabel("Replenishment preview");
  const recommendation = replenishment.locator("details").first();
  const disclosure = recommendation.locator("summary");
  await expect(replenishment.getByText("SP-LT-104 · Lighting")).toBeVisible();
  await expect(replenishment.getByText("96 units", { exact: true })).toBeVisible();
  await expect(replenishment.getByText("High priority", { exact: true })).toBeVisible();
  await expect(replenishment.locator("time").first()).toHaveAttribute("datetime", "2026-11-30T09:15:00.000Z");
  await expect(replenishment.locator("time").first()).toHaveText("2026-11-30 09:15 UTC");
  await disclosure.press("Enter");
  await expect(disclosure).toBeFocused();
  await expect(recommendation.getByText("Expected lead-time demand", { exact: true })).toBeVisible();
  await expect(recommendation.getByText("124 units", { exact: true })).toBeVisible();
  await expect(recommendation.getByText("Illustrative inbound order", { exact: true })).toBeVisible();

  const filter = activity.getByLabel("Sample movement type");
  await filter.focus();
  await expect(filter).toBeFocused();
  await filter.selectOption("received");
  await expect(activity.getByRole("listitem")).toHaveCount(1);
  await expect(activity.getByText("+120 units", { exact: true })).toBeVisible();
  await expect(activity.getByText("Ref DEMO-RCV-1042")).toBeVisible();
  await filter.selectOption("shipped");
  await expect(activity.getByText("-18 units", { exact: true })).toBeVisible();
  await expect(activity.getByText("SP-TL-116", { exact: true })).toBeVisible();
  await filter.selectOption("adjusted");
  await expect(activity.getByText("+4 units", { exact: true })).toBeVisible();
  await expect(activity.getByText(/^Ref /)).toHaveCount(0);
  await page.getByRole("radio", { name: "System" }).press("Space");
  await expect(page.locator("html")).toHaveClass(/\blight\b/);
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveClass(/\bdark\b/);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);

  await preview.selectOption("loading");
  await expect(replenishment).toHaveAttribute("aria-busy", "true");
  await expect(replenishment.getByRole("status")).toHaveText("Loading Replenishment insights");
  await preview.selectOption("empty");
  await expect(replenishment.getByText("No recommendations", { exact: true })).toBeVisible();
  await preview.selectOption("unavailable");
  await expect(replenishment.getByText("Product reorder planning")).toBeVisible();
  await preview.selectOption("error");
  await expect(replenishment.getByRole("alert")).toContainText("Unable to load suggestions");
  expect(errors).toEqual([]);
});

test("Inventory health and stockout risk preview coverage, empty and unavailable states", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 780 });
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "light" });
  await page.goto("/dev/components?lab=dashboard");
  const health = page.getByRole("article", { name: "Inventory health" });
  const risk = page.getByRole("article", { name: "Stockout risk" });
  const preview = health.getByLabel("Health and risk sample");
  await expect(health.getByText("248 total products")).toBeVisible();
  await expect(health.getByText("87.1%")).toBeVisible();
  await expect(risk.getByText("Sample assessments cover 248 of 248 products", { exact: false })).toBeVisible();
  await expect(risk.locator(".echart-plot svg")).toBeVisible();
  const help = health.getByRole("button", { name: "About inventory health" });
  await help.scrollIntoViewIfNeeded();
  await help.press("Enter");
  await expect(page.getByRole("tooltip")).toContainText("Zero stock is out of stock");
  await help.press("Escape");
  await expect(page.getByRole("tooltip")).toHaveCount(0);
  await preview.selectOption("partial");
  await expect(health.getByText("0.8%")).toBeVisible();
  await expect(health.locator(".health-track > [data-band=unknown]")).toHaveCount(1);
  await risk.getByText("View data table").press("Enter");
  const storage = risk.getByRole("row").filter({ hasText: "Storage" });
  await expect(storage.getByRole("cell", { name: "Missing", exact: true })).toBeVisible();
  await expect(storage).toContainText("0 of 49 assessed");
  await page.getByRole("radio", { name: "System" }).press("Space");
  await expect(page.locator("html")).toHaveClass(/\blight\b/);
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveClass(/\bdark\b/);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await preview.selectOption("empty");
  await expect(health.getByText("0 total products")).toBeVisible();
  await expect(health.getByText("No products in this catalog.")).toBeVisible();
  await expect(risk.getByText("Risk not assessed")).toBeVisible();
  await expect(risk.locator(".echart-plot")).toHaveCount(0);
  await preview.selectOption("unavailable");
  await expect(health.getByText("Requires counts and stock thresholds.")).toBeVisible();
  await expect(health.getByText("0 total products")).toHaveCount(0);
});

test("Demand intelligence filters one plot, toggles series and preserves the complete table", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/dev/components?lab=dashboard");
  const panel = page.getByRole("article", { name: "Demand intelligence" });
  const plot = panel.locator(".echart-plot");
  const svg = plot.locator("svg");
  await expect(svg).toBeVisible();
  const instance = await plot.getAttribute("_echarts_instance_");
  const view = panel.getByLabel("Demand preview");
  await view.selectOption("bounds");
  await expect(panel.getByText("Forecast starts Dec 1, 2026")).toBeVisible();
  await expect(panel.getByText("Select one product to see its illustrative bounds.")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Prediction bounds" })).toHaveCount(0);
  await panel.getByLabel("Category", { exact: true }).selectOption("tools");
  await expect(panel.getByLabel("Product", { exact: true }).locator("option")).toHaveText(["All products", "Socket set", "Bit driver"]);
  await panel.getByLabel("Product", { exact: true }).selectOption("socket");
  const interval = panel.getByRole("button", { name: "Prediction bounds" });
  const forecast = panel.getByRole("button", { name: "Illustrative forecast" });
  await expect(interval).toHaveAttribute("aria-pressed", "true");
  await expect(svg.locator("path[fill-opacity='0.2']").first()).toBeAttached();
  await expect.poll(() => svg.locator("path[stroke-dasharray]").evaluateAll((paths) =>
    paths.filter((path) => /^M([\d.]+) [\d.]+L\1 [\d.]+$/.test(path.getAttribute("d") ?? "")).length)).toBe(1);
  await plot.hover({ position: { x: Math.round((await plot.boundingBox())!.width * .9), y: 90 } });
  await expect(svg.getByText(/Illustrative forecast: \d/)).toBeVisible();
  await expect(svg.getByText(/Interval: \d+ to \d+/)).toBeVisible();
  await interval.press("Space");
  await expect(interval).toHaveAttribute("aria-pressed", "false");
  await expect(svg.locator("path[fill-opacity='0.2']")).toHaveCount(0);
  await forecast.press("Space");
  await expect(forecast).toHaveAttribute("aria-pressed", "false");
  await panel.getByText("View data table").press("Enter");
  const table = panel.getByRole("table");
  await expect(table.getByRole("row", { name: /^Nov 5, / }).getByRole("cell", { name: "0", exact: true })).toBeVisible();
  await expect(table.getByRole("row", { name: /^Dec 1, / })).toContainText("Outside period");
  await expect(table.getByRole("row", { name: /^Dec 4, / }).getByRole("cell", { name: "Missing", exact: true })).toHaveCount(2);
  await expect(table.getByRole("row")).toHaveCount(41);
  await expect(plot).toHaveAttribute("_echarts_instance_", instance!);
  await page.emulateMedia({ colorScheme: "light" });
  await page.getByRole("radio", { name: "System" }).press("Space");
  await expect(page.locator("html")).toHaveClass(/\blight\b/);
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveClass(/\bdark\b/);
  await page.setViewportSize({ width: 320, height: 780 });
  await expect.poll(async () => Number(await svg.getAttribute("width"))).toBeLessThan(320);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await expect(plot).toHaveAttribute("_echarts_instance_", instance!);
  await page.getByRole("button", { name: "Sales dates" }).press("Enter");
  const dates = page.getByRole("dialog", { name: "Sample sales dates" });
  await dates.getByLabel("Start date").fill("2026-12-01");
  await dates.getByLabel("End date").fill("2026-12-05");
  await dates.getByRole("button", { name: "Apply dates" }).press("Enter");
  await expect(table.getByRole("row")).toHaveCount(11);
  await expect(table.getByRole("columnheader", { name: "Recorded sales" })).toHaveCount(0);
  await expect(plot).toHaveAttribute("_echarts_instance_", instance!);
  await panel.getByLabel("Category", { exact: true }).selectOption("storage");
  await expect(panel.getByText("No sample sales in this range")).toBeVisible();
  await expect(plot).toHaveCount(0);
});

test("Demand intelligence shows loading, unavailable and error and disposes the plot", async ({ page }) => {
  await page.goto("/dev/components?lab=dashboard");
  const panel = page.getByRole("article", { name: "Demand intelligence" });
  const plot = panel.locator(".echart-plot");
  await expect(plot.locator("svg")).toBeVisible();
  const oldPlot = await plot.elementHandle();
  const view = panel.getByLabel("Demand preview");
  await view.selectOption("loading");
  await expect(panel).toHaveAttribute("aria-busy", "true");
  await expect(plot).toHaveCount(0);
  expect(await oldPlot?.getAttribute("_echarts_instance_")).toBe("");
  await oldPlot?.dispose();
  await view.selectOption("unavailable");
  await expect(panel.getByText("Forecasts by product")).toBeVisible();
  await view.selectOption("error");
  await expect(panel.getByRole("alert")).toContainText("The sales and forecast data could not be loaded");
  await view.selectOption("forecast");
  await expect(plot.locator("svg")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Prediction bounds" })).toHaveCount(0);
});

test("Dashboard Lab shows exact accessible values, semantic trends and reduced-motion snapshot updates", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 780 });
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "light" });
  await page.goto("/dev/components?lab=dashboard");
  const metrics = page.locator(".overview-metrics");
  const stock = metrics.getByRole("article", { name: "Stock on hand" });
  const low = metrics.getByRole("article", { name: "Low stock" });
  const orders = metrics.getByRole("article", { name: "Open orders" });
  await expect(stock.locator(".metric > .sr-only")).toHaveText("118,460 units");
  await expect(stock.locator(".animated-number > [aria-hidden]")).toHaveText("118.5K");
  await expect(stock.locator(".metric-change")).toHaveAttribute("data-trend-tone", "neutral");
  await expect(low.locator(".metric-change")).toHaveAttribute("data-trend-tone", "warning");
  await expect(orders.locator(".metric-change")).toHaveCount(0);
  await expect(orders.locator(".card-footer")).toHaveText("0 on Oct 31");
  await expect(metrics.locator(".sparkline-trace")).toHaveCount(4);
  await expect(metrics.locator(".echart-plot")).toHaveCount(0);
  await expect(stock.locator("figcaption")).toContainText("Aug 31 Missing");
  await page.getByRole("radio", { name: "System" }).press("Space");
  await expect(page.locator("html")).toHaveClass(/\blight\b/);
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveClass(/\bdark\b/);
  const switcher = page.getByRole("switch", { name: "October KPI snapshot" });
  await switcher.press("Space");
  expect(await orders.locator(".animated-number > [aria-hidden]").textContent()).toBe("0");
  await expect(orders.locator(".metric-change")).toContainText("-100%");
  await expect(orders.locator(".metric-change")).toHaveAttribute("data-trend-tone", "neutral");
  await expect(stock.locator(".animated-number > [aria-hidden]")).toHaveText("109.2K");
  await expect(metrics.locator("article")).toHaveCount(4);
  expect(await metrics.evaluate((grid) => Array.from(grid.children).every((card) =>
    card.scrollWidth <= card.clientWidth + 1))).toBe(true);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await switcher.press("Space");
  await expect(stock.locator(".animated-number > [aria-hidden]")).toHaveText("118.5K");
});

test("metric definitions open on touch", async ({ browser }) => {
  const context = await browser.newContext({ hasTouch: true, viewport: { width: 320, height: 780 } });
  try {
    const page = await context.newPage();
    const { siteOrigin } = await import("./auth/provider");
    await page.goto(siteOrigin + "/dev/components?lab=dashboard");
    await page.getByRole("button", { name: "About Stock on hand" }).tap();
    await expect(page.getByRole("tooltip")).toContainText("118,460 units");
    await page.getByRole("heading", { name: "Inventory overview" }).tap();
    await expect(page.getByRole("tooltip")).toHaveCount(0);
  } finally {
    await context.close();
  }
});

test("busy and disabled buttons are inert and expose distinct states", async ({ page }) => {
  const busy = page.getByRole("button", { name: "Saving…" });
  const disabled = page.getByRole("button", { name: "Disabled" });
  for (const button of [busy, disabled]) {
    await expect(button).toBeDisabled();
    await button.evaluate((element) => element.focus());
    await expect(button).not.toBeFocused();
  }
  await expect(busy).toHaveAttribute("aria-busy", "true");
  await expect(disabled).not.toHaveAttribute("aria-busy", "true");
  await expect(page.getByRole("progressbar", { name: "Determinate", exact: true })).toHaveAttribute("value", "64");
  await expect(page.getByRole("progressbar", { name: "Indeterminate" })).not.toHaveAttribute("value");
});

for (const [trigger, title, close, last, preset] of [
  ["Discard draft", "Discard draft?", "Close dialog", "Discard", "sp-dialog"],
  ["Open sheet", "Display options", "Close sheet", "Done", "sp-sheet"],
]) {
  test(`${title} traps keyboard focus, closes on Escape and returns focus`, async ({ page }) => {
    const completed = await recordMotion(page);
    const opener = page.getByRole("button", { name: trigger });
    await opener.press("Enter");
    const dialog = page.getByRole("dialog", { name: title });
    const first = dialog.getByRole("button", { name: close });
    await expect(first).toBeFocused();
    await completed(preset + "-in");
    await page.keyboard.press("Shift+Tab");
    await expect(dialog.getByRole("button", { name: last, exact: true })).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(first).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(opener).toBeFocused();
    await completed(preset + "-out");
  });
}

test("field validation associates both hint and error and recovers on edit", async ({ page }) => {
  const field = page.getByRole("textbox", { name: "View name" });
  await expect(page.getByRole("textbox", { name: "Workspace" })).toBeDisabled();
  await field.fill("ab");
  await expect(field).toHaveAttribute("aria-invalid", "true");
  await expect(field).toHaveAccessibleDescription("Enter at least three characters. View name is too short.");
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("View name is too short.");
  await field.fill("Receiving");
  await expect(field).not.toHaveAttribute("aria-invalid", "true");
  await expect(field).toHaveAccessibleDescription("Enter at least three characters.");
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

test("selection controls, tooltip and chart table work from the keyboard", async ({ page }) => {
  const select = page.getByRole("combobox", { name: "Period" });
  await select.press("m");
  await expect(select).toHaveValue("Month");
  const checkbox = page.getByRole("checkbox", { name: "Include labels" });
  const toggle = page.getByRole("switch", { name: "Compact view" });
  await checkbox.press("Space");
  await expect(checkbox).not.toBeChecked();
  await toggle.press("Space");
  await expect(toggle).toBeChecked();

  const showTable = page.getByRole("button", { name: "Show data table" });
  await showTable.focus();
  await expect(page.getByRole("tooltip")).toHaveText("Show data table");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("tooltip")).toBeHidden();
  await showTable.press("Enter");
  await expect(page.getByRole("article", { name: "Receiving volume" }).getByRole("table").getByRole("row")).toHaveCount(5);
});

test("tabs switch metric and chart states with keyboard navigation and retry", async ({ page }) => {
  const chart = page.getByRole("article", { name: "Receiving volume" });
  const metric = page.getByRole("article", { name: "Units received" });
  await expect(metric).toContainText("+8.4%");
  await expect(page.getByText("Inventory counts needed")).toBeVisible();
  await page.getByRole("tab", { name: "Preview" }).press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Loading" })).toHaveAttribute("aria-selected", "true");
  await expect(metric).toHaveAttribute("aria-busy", "true");
  await expect(metric.getByRole("status")).toHaveText("Loading Units received");
  await expect(chart.getByRole("status")).toHaveText("Loading Receiving volume");
  await page.keyboard.press("ArrowRight");
  await expect(chart.getByRole("heading", { name: "No data available" })).toBeVisible();
  await expect(metric).not.toContainText("%");
  await page.keyboard.press("ArrowRight");
  await expect(metric).toHaveAttribute("data-state", "error");
  await expect(metric).toContainText("Couldn’t load sample receipts");
  await expect(chart.getByRole("alert")).toContainText("Unable to load chart");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("tab", { name: "Preview" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Preview" })).toBeFocused();
  await expect(chart.getByRole("list")).toBeVisible();
});

test("feedback changes tone and toast notifications can be dismissed", async ({ page }) => {
  await page.getByRole("button", { name: "Danger" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("could not be loaded");
  const completed = await recordMotion(page);
  await page.getByRole("button", { name: "Show toast" }).click();
  const dismiss = page.getByRole("button", { name: "Dismiss notification" });
  await expect(dismiss).toBeVisible();
  await completed("sp-toast-in");
  await dismiss.press("Enter");
  await expect(dismiss).toBeHidden();
  await completed("sp-toast-out");
});

test("controls follow dark, light and system with reduced motion at phone and desktop widths", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" || /hydrat/i.test(message.text())) errors.push(message.text());
  });
  await page.reload();
  await expect(page.getByRole("radio", { name: "Dark" })).toBeChecked();
  const input = page.getByRole("textbox", { name: "View name" });
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await page.evaluate(() => document.fonts.ready);
  await expect(page.getByRole("button", { name: "Saving…" }).locator("svg")).toHaveCSS("animation-name", "none");
  for (const [theme, background] of [
    ["Dark", "rgb(16, 16, 16)"], ["Light", "rgb(246, 245, 243)"], ["System", "rgb(246, 245, 243)"],
  ]) {
    await page.getByRole("radio", { name: theme }).press("Space");
    await expect(input).toHaveCSS("background-color", background);
    for (const width of [320, 375, 390, 768, 1024, 1440, 1920]) {
      await page.setViewportSize({ width, height: 840 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    }
  }
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(input).toHaveCSS("background-color", "rgb(16, 16, 16)");
  expect(errors).toEqual([]);
});

test("a sample update animates formatted numbers once, without changing their width", async ({ page }) => {
  const lab = page.getByRole("region", { name: "Motion Lab" });
  const values = lab.locator(".animated-number [aria-hidden=true]");
  await expect(values).toHaveText(["1,284", "1.240,50", "$1,328.50", "64%"]);
  await page.evaluate(() => document.fonts.ready);
  await values.first().evaluate((element) => {
    const counter = element.parentElement!;
    const width = counter.getBoundingClientRect().width;
    new MutationObserver(() => {
      performance.mark("counter-frame", { detail: element.textContent });
      if (counter.getBoundingClientRect().width !== width) performance.mark("counter-resized");
    }).observe(element, { childList: true, characterData: true, subtree: true });
  });
  const completed = await recordMotion(page);
  await lab.getByRole("button", { name: "Update sample" }).click();
  await completed("progress-fill");
  await expect(values).toHaveText(["1,862", "2.450,75", "$1,784.25", "87%"]);
  await expect(lab.locator(".animated-number > :not([aria-hidden])")).toHaveText([
    "1,862", "2.450,75", "$1,784.25", "87%",
  ]);
  const frames = () => page.evaluate(() => performance.getEntriesByName("counter-frame").length);
  const count = await frames();
  const intermediate = await page.evaluate(() => performance.getEntriesByName("counter-frame").some((entry) =>
    entry instanceof PerformanceMark && !["1,284", "1,862"].includes(entry.detail),
  ));
  expect(intermediate).toBe(true);
  expect(await page.evaluate(() => performance.getEntriesByName("counter-resized").length)).toBe(0);
  await page.getByRole("radio", { name: "Dark" }).press("ArrowLeft");
  await completed("theme-control::before");
  await expect(page.locator("html")).toHaveClass(/\blight\b/);
  expect(await frames()).toBe(count);
  await lab.getByRole("button", { name: "Update sample" }).click();
  await expect(values).toHaveText(["1,284", "1.240,50", "$1,328.50", "64%"]);
});

test("the active tab indicator follows the selection, and replay completes the chosen preset", async ({ page }) => {
  const completed = await recordMotion(page);
  const lab = page.getByRole("region", { name: "Motion Lab" });
  await lab.getByRole("tab", { name: "Slide" }).press("ArrowRight");
  await completed("sp-scale");
  const scale = lab.getByRole("tab", { name: "Scale" });
  await expect(scale).toBeFocused();
  await expect.poll(() => scale.evaluate((tab) => {
    const indicator = tab.querySelector(".tab-indicator")?.getBoundingClientRect();
    const bounds = tab.getBoundingClientRect();
    return indicator && Math.abs(bounds.left - indicator.left) < 1 && Math.abs(bounds.width - indicator.width) < 1;
  })).toBe(true);
  await page.evaluate(() => performance.clearMarks("sp-scale"));
  await lab.getByRole("button", { name: "Replay" }).click();
  await completed("sp-scale");
  await lab.getByRole("switch", { name: "Show skeletons" }).check();
  await expect(lab.getByRole("tabpanel").getByRole("status")).toHaveText("Loading sample");
  const shimmer = () => lab.locator(".skeleton").first().evaluate((el) => getComputedStyle(el, "::after").animationName);
  await expect.poll(shimmer).toBe("sp-shimmer");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect.poll(shimmer).toBe("none");
});

test("reduced motion updates instantly and preserves overlay keyboard behavior", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const lab = page.getByRole("region", { name: "Motion Lab" });
  await expect(lab.getByText("Reduced motion", { exact: true })).toBeVisible();
  await lab.getByRole("button", { name: "Update sample" }).press("Enter");
  expect(await lab.locator(".animated-number [aria-hidden=true]").allTextContents()).toEqual([
    "1,862", "2.450,75", "$1,784.25", "87%",
  ]);
  await lab.getByRole("tab", { name: "Stagger" }).click();
  await lab.getByRole("button", { name: "Replay" }).press("Enter");
  await expect(lab.locator(".lab-steps > span").first()).toHaveCSS("animation-name", "none");
  await expect(lab.locator(".progress-fill").first()).toHaveCSS("transition-duration", "0s");
  const opener = lab.getByRole("button", { name: "Open sheet" });
  await opener.press("Enter");
  const drawer = page.getByRole("dialog");
  await expect(drawer).toHaveCSS("animation-name", "none");
  await expect(drawer.getByRole("button", { name: "Close sheet" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(opener).toBeFocused();
});

test("hover elevation and press feedback apply to interactive controls only", async ({ page }) => {
  const lab = page.getByRole("region", { name: "Motion Lab" });
  const card = lab.getByRole("article").filter({ hasText: "Entrance presets" });
  const replay = card.getByRole("button", { name: "Replay" });
  const animated = await recordMotion(page);
  await replay.hover();
  await animated("panel");
  await expect(card).not.toHaveCSS("transform", "none");
  await page.mouse.down();
  try {
    await expect.poll(() => replay.evaluate((element) =>
      new DOMMatrix(getComputedStyle(element).transform).a,
    )).toBeLessThan(1);
  } finally {
    await page.mouse.up();
  }
  const staticCard = lab.getByRole("article", { name: "Currency" });
  await staticCard.hover();
  await expect(staticCard).toHaveCSS("transform", "none");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await replay.hover();
  await expect(card).toHaveCSS("transform", "none");
  await expect(replay).toHaveCSS("transform", "none");
});
