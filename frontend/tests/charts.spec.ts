import { expect, test } from "@playwright/test";

test("Chart Lab renders all three plots and exposes summaries and data tables", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" || /hydrat/i.test(message.text())) errors.push(message.text());
  });
  await page.goto("/dev/components");
  const lab = page.getByRole("region", { name: "Chart Lab" });
  await expect(lab.getByText("Sample data for component testing.")).toBeVisible();

  for (const [title, plottedLabel, firstValue] of [
    ["Daily receipts", "Mon", "31"],
    ["Receipts by location", "North", "128"],
    ["Orders by channel", "1", "56"],
  ]) {
    const card = lab.getByRole("article", { name: title });
    await expect(card.locator(".echart-plot svg text").filter({ hasText: new RegExp(`^${plottedLabel}$`) }).first()).toBeVisible();
    await expect(card.locator(".echart-plot")).toHaveAttribute("aria-hidden", "true");
    await expect(card.locator("figcaption")).toContainText(/sample/i);
    await card.getByText("View data table", { exact: true }).press("Enter");
    await expect(card.getByRole("table").getByRole("cell", { name: firstValue, exact: true })).toBeVisible();
  }
  expect(errors).toEqual([]);
});

test("theme and container size update the same chart instance", async ({ page }) => {
  await page.goto("/dev/components");
  const plot = page.getByRole("article", { name: "Daily receipts" }).locator(".echart-plot");
  const svg = plot.locator("svg");
  const label = svg.locator("text").filter({ hasText: /^Mon$/ });
  await expect(label).toBeVisible();
  const dark = await label.getAttribute("fill");
  const instance = await plot.getAttribute("_echarts_instance_");

  await page.getByRole("radio", { name: "Light" }).press("Space");
  await expect(label).not.toHaveAttribute("fill", dark!);
  const light = await label.getAttribute("fill");
  await page.emulateMedia({ colorScheme: "dark" });
  await page.getByRole("radio", { name: "System" }).press("Space");
  await expect(label).toHaveAttribute("fill", dark!);
  await page.emulateMedia({ colorScheme: "light" });
  await expect(label).toHaveAttribute("fill", light!);

  const width = await svg.getAttribute("width");
  await plot.evaluate((element) => { element.style.width = "235px"; });
  await expect(svg).toHaveAttribute("width", "235");
  expect(width).not.toBe("235");
  await plot.evaluate((element) => element.style.removeProperty("width"));
  await page.setViewportSize({ width: 320, height: 700 });
  await expect.poll(async () => Number(await svg.getAttribute("width"))).toBeLessThan(320);
  expect(await page.locator("html").evaluate((element) => element.scrollWidth)).toBe(320);
  await expect(plot).toHaveAttribute("_echarts_instance_", instance!);
});

test("empty ChartCards dispose their plots and can mount them again", async ({ page }) => {
  await page.goto("/dev/components");
  const lab = page.getByRole("region", { name: "Chart Lab" });
  const plots = lab.locator(".echart-plot");
  await expect(lab.locator(".echart-plot svg")).toHaveCount(3);
  const oldPlots = await plots.elementHandles();
  const toggle = lab.getByRole("switch", { name: "Show sample charts" });
  await toggle.press("Space");
  await expect(lab.getByRole("heading", { name: "No data available" })).toHaveCount(3);
  await expect(plots).toHaveCount(0);
  for (const oldPlot of oldPlots) {
    expect(await oldPlot.getAttribute("_echarts_instance_")).toBe("");
    await oldPlot.dispose();
  }
  await toggle.press("Space");
  await expect(lab.locator(".echart-plot svg")).toHaveCount(3);
});
