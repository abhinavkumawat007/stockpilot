import { randomUUID } from "node:crypto";
import { expect, type Page } from "@playwright/test";
import { csvColumns } from "../../lib/sales";
import { siteOrigin } from "../auth/provider";
import { capture, catalogPath, create, login, setTheme, test } from "./fixture";

const path = "/dashboard/forecasts";
const day = "2025-01-28";
const quantities = Array.from({ length: 28 }, (_, i) => i === 0 ? 0 : 12 + (i * 7 % 11) + Math.floor(i / 3));

async function prepare(page: Page, id: string, units: number[]) {
  const csv_text = [csvColumns.join(","), ...units.map((value, i) =>
    [id, "2025-01-" + String(i + 1).padStart(2, "0"), "each", value, "customer_sales_report", "Synthetic report", "complete", "true"].join(","))].join("\n");
  const headers = { Origin: siteOrigin };
  const data = { filename: "test.csv", csv_text };
  const url = catalogPath + "sales/imports/";
  const preview = await page.request.post(url + "preview", { headers, data });
  expect(preview.status()).toBe(200);
  const commit = await page.request.post(url + "commit", { headers, data: { ...data,
    preview_digest: (await preview.json()).preview_digest, idempotency_key: randomUUID(), confirmed: true } });
  expect(commit.status()).toBe(201);
}

test("verified sales, chart, predictions, themes and responsive layout", async ({ page, accountFor }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" });
  await login(page, await accountFor());
  const product = await create(page, "products", { category_id: (await create(page, "categories", { name: "Components" })).id, name: "Precision bearing", sku: "BRG-6204", base_unit: "each" });
  await prepare(page, product.id, quantities);
  const initial = Date.now();
  await page.goto(path);
  const select = page.getByLabel("Product", { exact: true });
  await expect(select).toBeEnabled();
  const loaded = Date.now();
  const origin = page.getByLabel("Forecast origin (UTC)");
  await origin.fill("2099-02-01");
  await expect(page.getByText("Choose a completed UTC date.")).toBeVisible();
  await origin.fill(day);
  await setTheme(page, "Dark");
  const forecast = page.waitForResponse(r => r.url().includes("/forecasts?"));
  await page.evaluate(() => {
    const observer = new MutationObserver(() => {
      if (document.querySelector(".echart-plot") && !performance.getEntriesByName("chart-mounted").length) performance.mark("chart-mounted");
      if (document.querySelector(".echart-plot svg path")) {
        performance.mark("chart-ready");
        observer.disconnect();
      }
    });
    observer.observe(document.body, { subtree: true, childList: true });
  });
  const begin = Date.now();
  await select.selectOption(product.id);
  const res = await forecast;
  const received = Date.now();
  expect(res.headers()["cache-control"]).toContain("no-store");
  const model = (await res.json()).forecast;
  const rows = page.getByRole("table", { name: "Daily predictions" }).locator("tbody tr");
  await expect(rows).toHaveCount(28);

  await expect(page.locator(".echart-plot svg")).toBeVisible();
  const chartMs = await page.evaluate(() => performance.measure("plot", "chart-mounted", "chart-ready").duration);
  const requests = await page.evaluate(() => performance.getEntriesByType("resource").filter(e => e.name.includes("/api/inventory/forecasts?")).length);
  console.log({ initialMs: loaded - initial, requestMs: received - begin, chartMs, requests });
  expect(requests).toBe(1);
  expect(await rows.evaluateAll(items => items.map(r => Array.from(r.children, c => c.textContent)))).toEqual(
    model.predictions.map((p: { target_date: string; predicted_units: number }, i: number) => [String(i + 1), p.target_date, String(p.predicted_units), "each"]));
  const plot = page.locator(".echart-plot");
  await expect(plot).toHaveAttribute("aria-hidden", "true");
  await expect(plot.locator("svg text").filter({ hasText: "Units sold" })).toBeVisible();
  await plot.scrollIntoViewIfNeeded();
  const bounds = await plot.boundingBox();
  if (!bounds) throw new Error("Missing plot bounds");
  await page.mouse.move(bounds.x + bounds.width * 0.8, bounds.y + bounds.height / 2);
  await expect(plot.locator("svg")).toContainText(String(model.average_daily_units));
  await page.mouse.move(0, 0);
  await expect(page.getByRole("link", { name: /Check current replenishment/ }))
    .toHaveAttribute("href", "/dashboard/replenishment?product_id=" + product.id);
  const legend = page.getByRole("button", { name: "Recorded sales" });
  await legend.focus();
  await expect(legend).toBeFocused();
  await legend.press("Space");
  await expect(legend).toHaveAttribute("aria-pressed", "false");
  await legend.press("Space");
  await page.getByText("View data table").press("Enter");
  const chartRows = page.locator(".chart-data tbody tr");
  await expect(chartRows).toHaveCount(56);
  expect((await chartRows.locator("td:first-of-type").allTextContents()).slice(0, 28)).toEqual(quantities.map(String));
  expect((await chartRows.locator("td:last-of-type").allTextContents()).slice(28)).toEqual(Array(28).fill(String(model.average_daily_units)));
  await page.getByText("View data table").press("Enter");
  for (const theme of ["Dark", "Light"] as const) {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await setTheme(page, theme);
    for (const width of [1440, 1024, 768, 390, 320]) {
      await page.setViewportSize({ width, height: 920 });
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      if (width === 1440 || width === 390) await capture(page, "forecast-" + theme + width);
    }
  }
  const scroll = page.getByRole("region", { name: "Daily predictions" });
  await scroll.focus();
  await scroll.press("PageDown");
  await expect.poll(() => scroll.evaluate(node => node.scrollTop)).toBeGreaterThan(0);
  await origin.fill("2025-01-27");
  await expect(rows).toHaveCount(0);
  await expect(page.getByText("27 of 28 days eligible")).toBeVisible();
  await capture(page, "forecast-missing");
});

test("empty catalog, private selection, request failure and session expiry", async ({ page, accountFor }) => {
  await accountFor();
  await page.goto(path);
  await expect(page).toHaveURL(/login/);
  await login(page, await accountFor());
  await page.goto(path);
  await expect(page.getByText(/No matching products/)).toBeVisible();
  const other = await create(page, "products", { category_id: (await create(page, "categories", { name: "Components" })).id, name: "Other tenant", sku: "OTHER", base_unit: "each" });
  await page.context().clearCookies();
  await login(page, await accountFor());
  const own = await create(page, "products", { category_id: (await create(page, "categories", { name: "Components" })).id, name: "No history", sku: "NO-HISTORY", base_unit: "each" });
  await page.goto(path + "?product_id=" + other.id);
  await expect(page.getByLabel("Product", { exact: true })).toBeEnabled();
  await expect(page.locator("option").filter({ hasText: "Other tenant" })).toHaveCount(0);
  await page.route("**/forecasts?*", r => r.abort(), { times: 1 });
  await page.getByLabel("Product", { exact: true }).selectOption(own.id);
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByText("0 of 28 days eligible")).toBeVisible();
  await expect(page.getByRole("table")).toHaveCount(0);
  await capture(page, "forecast-empty");
  await page.context().clearCookies();
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await expect(page).toHaveURL(/login/);
});

test("a superseded request cannot replace an all-zero forecast", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Tools" });
  const product = (name: string) => create(page, "products", { category_id: category.id, name, sku: name, base_unit: "each" });
  const slow = await product("Slow");
  const zero = await product("Zero");
  await prepare(page, zero.id, quantities.map(() => 0));
  await page.goto(path);
  await page.getByLabel("Forecast origin (UTC)").fill(day);
  const select = page.getByLabel("Product", { exact: true });
  let release = () => {};
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/forecasts?*", async route => {
    const response = await route.fetch();
    await gate;
    await route.fulfill({ response });
  }, { times: 1 });
  const started = page.waitForRequest(r => r.url().includes(slow.id));
  await select.selectOption(slow.id);
  await started;
  await page.getByLabel("Find product").fill("Zero");
  await expect(page.locator("option").filter({ hasText: "Zero" })).toHaveCount(1);
  await select.selectOption(zero.id);
  const rows = page.getByRole("table", { name: "Daily predictions" }).locator("tbody tr");
  await expect(rows).toHaveCount(28);
  release();
  await expect(rows.first().locator("td").nth(1)).toHaveText("0");
  await expect(page.getByText("28 / 28")).toBeVisible();
  await page.route("**/forecasts?*", r => r.fulfill({ status: 503, json: { detail: "Service unavailable" } }), { times: 1 });
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await expect(page.getByText(/Service unavailable/)).toBeVisible();
  await expect(rows).toHaveCount(0);
});

test("27 days, replay, day 28, concurrent correction and rapid origin changes", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Audit" });
  const { id } = await create(page, "products", { name: "Test part", sku: "AUDIT", category_id: category.id, base_unit: "each" });
  const first = quantities.slice(0, 27);
  await prepare(page, id, first);
  await prepare(page, id, first);
  const url = catalogPath + "sales";
  const headers = { Origin: siteOrigin };
  const list = await page.request.get(url + "?product_id=" + id);
  expect((await list.json()).total).toBe(27);
  const requests: string[] = [];
  page.on("request", r => {
    const path = new URL(r.url()).pathname;
    if (path === url || path === catalogPath + "forecasts") requests.push(path);
  });
  await page.goto(path);
  const origin = page.getByLabel("Forecast origin (UTC)");
  await origin.fill(day);
  await page.getByLabel("Product", { exact: true }).selectOption(id);
  await expect(page.getByText("27 of 28 days eligible")).toBeVisible();
  const values = { base_unit: "each", units_sold: 1, source_kind: "customer_sales_report",
    source_reference: "Synthetic record", coverage_status: "complete", attested: true };
  const saved = await page.request.post(url, { headers, data: { ...values, product_id: id, business_date: day, idempotency_key: randomUUID() } });
  expect(await saved.json()).toMatchObject({ revision: 1, provenance: "user_attested", coverage_status: "complete" });
  const refresh = page.getByRole("button", { name: "Refresh", exact: true });
  const rows = page.getByRole("table", { name: "Daily predictions" }).locator("tbody tr");
  const total = first.reduce((a, b) => a + b, 1);
  await page.route("**/forecasts?*", async route => {
    const response = await route.fetch();
    expect((await response.json()).history[27]).toEqual({ revision: 1, units_sold: 1, business_date: day });
    const correction = await page.request.post(url + "/" + id + "/" + day + "/corrections", { headers,
      data: { ...values, units_sold: 29, idempotency_key: randomUUID(), expected_revision: 1, correction_reason: "Updated report" } });
    expect(await correction.json()).toMatchObject({ revision: 2, previous_revision: 1 });
    await route.fulfill({ response });
  }, { times: 1 });
  await refresh.click();
  await expect(rows).toHaveCount(28);
  await expect(rows.first().locator("td").nth(1)).toHaveText(String(total / 28));
  await expect(page.locator(".chart-data tbody tr").nth(27).locator("td").first()).toHaveText("1");
  await refresh.click();
  await expect(rows.first().locator("td").nth(1)).toHaveText(String((total + 28) / 28));
  await expect(page.locator(".chart-data tbody tr").nth(27).locator("td").first()).toHaveText("29");
  await expect(page.locator(".forecast-metrics .metric").first()).toHaveText(String(total + 28));
  expect(requests).toEqual(Array(3).fill(catalogPath + "forecasts"));
  let release = () => {};
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/forecasts?*", async route => {
    const old = await route.fetch();
    await gate;
    await route.fulfill({ response: old });
  }, { times: 1 });
  const started = page.waitForRequest(r => r.url().includes("2025-01-27"));
  await origin.fill("2025-01-27");
  await started;
  await expect(rows).toHaveCount(0);
  await origin.fill(day);
  await expect(rows).toHaveCount(28);
  release();
  await expect(page.getByText("28 / 28")).toBeVisible();
});
