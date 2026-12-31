import { resolve } from "node:path";
import { randomUUID } from "node:crypto";
import { expect, type Page } from "@playwright/test";
import { csvColumns } from "../../lib/sales";
import { siteOrigin } from "../auth/provider";
import { action, capture, catalogPath, create, dialog, inventoryPath, login, setTheme, test } from "./fixture";

const path = "/dashboard/replenishment";
const api = catalogPath + "replenishment/";
const headers = { Origin: siteOrigin };
const day = (offset: number) => new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10);
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const shot = async (page: Page, name: string) => {
  const folder = process.env.INVENTORY_E2E_CAPTURE_DIR;
  if (process.env.CAPTURE_REPLENISHMENT && folder) {
    await page.evaluate(() => window.scrollTo(0, 0));
    const path = resolve(folder, name + ".png");
    if (name === "policy") await page.screenshot({ path, animations: "disabled" });
    else if (name === "baseline") await page.locator(".plan-chart").screenshot({ path, animations: "disabled" });
    else await capture(page, name);
  }
};

async function fixture(page: Page, stock = 76) {
  const category = await create(page, "categories", { name: "Drive systems" });
  const product = await create(page, "products", { name: "Precision bearing 6204", sku: "BRG-6204", base_unit: "each", category_id: category.id });
  const vendor = await create(page, "suppliers", { name: "Fixture Industrial Supply" });
  const link = catalogPath + "suppliers/" + vendor.id + "/products/" + product.id;
  expect((await page.request.patch(link, { headers, data: { lead_time_days: 4, minimum_order_quantity: 19 } })).status()).toBe(200);
  expect((await page.request.post(catalogPath + "products/" + product.id + "/opening-stock", {
    headers, data: { quantity: stock, idempotency_key: randomUUID(), reason: "Synthetic opening count" },
  })).status()).toBe(201);
  const csv_text = [csvColumns.join(","), ...Array.from({ length: 28 }, (_, i) =>
    [product.id, day(i - 28), "each", 8 + i % 2, "customer_sales_report", "Synthetic report", "complete", "true"].join(","))].join("\n");
  const data = { filename: "fixture.csv", csv_text };
  const imports = catalogPath + "sales/imports/";
  const preview = await page.request.post(imports + "preview", { headers, data });
  expect(preview.status()).toBe(200);
  expect((await page.request.post(imports + "commit", { headers, data: { ...data,
    preview_digest: (await preview.json()).preview_digest, idempotency_key: randomUUID(), confirmed: true } })).status()).toBe(201);
  const key = "?product_id=" + product.id;
  const terms = (await (await page.request.get(api + "readiness" + key)).json()).suppliers[0];
  async function approve(revision: number, strict = false) {
    const response = await page.request.put(api + "policies" + key, { headers, data: {
      expected_revision: revision, approved: true, supplier_id: vendor.id, terms_updated_at: terms.terms_updated_at,
      base_unit: "each", lead_time_basis: "calendar_days", review_days: 7, safety_stock_units: 15, order_multiple: 6,
      reservation_mode: strict ? "strict" : "owner_attests_no_reservations",
    } });
    expect(response.status()).toBe(200);
  }
  async function delivery(offset: number) {
    const po = await page.request.post(catalogPath + "purchase-orders", { headers, data: {
      supplier_id: vendor.id, reference: "PO-FIX", currency: "USD", order_date: day(-4), expected_delivery_date: day(offset),
      items: [{ product_id: product.id, ordered_quantity: 24, unit_cost: "3.5000" }],
    } });
    expect(po.status()).toBe(201);
    const id = (await po.json()).id;
    expect((await page.request.post(catalogPath + "purchase-orders/" + id + "/submit", { headers })).status()).toBe(200);
    return String(id);
  }
  return { id: product.id, vendor: vendor.id, category: category.id, key, approve, delivery };
}

test("protected navigation, cold start, product switching and expired session", async ({ page, accountFor }) => {
  const account = await accountFor();
  await page.goto(path);
  await expect(page).toHaveURL(/\/login/);
  await login(page, account);
  await page.getByRole("link", { name: "Replenishment", exact: true }).click();
  await expect(page.getByText(/No matching products/)).toBeVisible();
  const category = await create(page, "categories", { name: "Hardware" });
  const first = await create(page, "products", { name: "Adjustable collar", sku: "AC-021", base_unit: "each", category_id: category.id });
  const other = await create(page, "products", { name: "Split collar", sku: "SC-011", base_unit: "box", category_id: category.id });
  await page.goto(path + "?product_id=invalid");
  await expect(page.getByText(/could not be opened/)).toBeVisible();
  await page.getByLabel("Find product").fill("AC-021");
  await page.getByLabel("Product", { exact: true }).selectOption(first.id);
  await expect(page.getByText("Record an opening count.")).toBeVisible();
  await expect(page.getByText(/Complete the last 28/)).toBeVisible();
  await expect(page.getByText(/Choose and approve/)).toBeVisible();
  await expect(page.getByText("Withheld")).toBeVisible();
  await shot(page, "readiness");
  await page.getByLabel("Find product").fill("");
  const pattern = "**/replenishment/exposure?product_id=" + first.id;
  await page.route(pattern, route => route.abort());
  await button(page, "Refresh").click();
  await expect(page.getByText("Planning evidence unavailable")).toBeVisible();
  await page.unroute(pattern);
  let release = () => {};
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route(pattern, async route => { const response = await route.fetch(); await gate; await route.fulfill({ response }); });
  const started = page.waitForRequest(pattern);
  await button(page, "Retry").click();
  await started;
  await page.getByLabel("Product", { exact: true }).selectOption(other.id);
  await expect(page.getByText(/SC-011 · box/)).toBeVisible();
  release();
  await expect(page.getByText("Record an opening count.")).toBeVisible();
  await expect(page.getByText(/AC-021 · each/)).toHaveCount(0);
  await page.context().clearCookies();
  await button(page, "Refresh").click();
  await expect(page).toHaveURL(/\/login/);
});

test("owner approval, fractional chart, three common-evidence comparisons and reset", async ({ page, accountFor, browserName }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" });
  await login(page, await accountFor());
  const setup = await fixture(page);
  const delivery = await setup.delivery(3);
  const operations: string[] = [];
  page.on("request", request => {
    if (request.url().includes(catalogPath)) operations.push(request.method() + " " + new URL(request.url()).pathname);
  });
  const entry = Date.now();
  await button(page, "Open command palette").press("Enter");
  const query = page.getByRole("combobox", { name: "Find a destination" });
  await query.fill("replenishment");
  await query.press("Enter");
  await expect(page).toHaveURL(path);
  const select = page.getByLabel("Product", { exact: true });
  await expect(select).toBeEnabled();
  const selected = Date.now();
  await select.selectOption(setup.id);
  await expect(button(page, "Planning policy")).toBeVisible();
  const loaded = Date.now();
  await button(page, "Planning policy").press("Enter");
  const editor = dialog(page, "Planning policy");
  await editor.getByLabel("Planning supplier").selectOption(setup.vendor);
  await editor.getByLabel("Lead time basis").selectOption("calendar_days");
  await editor.getByLabel("Review interval (days)").fill("7");
  await editor.getByLabel("Fixed safety stock").fill("15");
  await editor.getByLabel("Order multiple").fill("6");
  await editor.getByLabel("Reservation treatment").selectOption("owner_attests_no_reservations");
  await shot(page, "policy");
  await button(page, "Review policy").press("Enter");
  await button(page, "Approve policy").click();
  await expect(editor.getByRole("checkbox")).toBeFocused();
  expect(operations.filter(r => r.startsWith("PUT"))).toHaveLength(0);
  await editor.getByRole("checkbox").press("Space");
  const ready = page.waitForResponse(r => r.url().includes(api + "exposure"));
  await button(page, "Approve policy").press("Enter");
  await ready;
  const render = Date.now();
  const chart = page.locator(".plan-chart .echart-plot svg");
  await expect(chart).toBeVisible();
  const plotted = Date.now();
  await expect(page.getByText("24 each", { exact: true }).first()).toBeVisible();
  await expect(page.getByText(/Gap 17\/2 · \+21\/2 for MOQ · \+5/)).toBeVisible();
  await expect(page.getByText("Fixture Industrial Supply", { exact: true }).first()).toBeVisible();
  const rows = page.locator("#coverage-days tbody tr");
  await expect(rows).toHaveCount(28);
  await expect(rows.first()).toContainText("135/2");
  await expect(rows.nth(3)).toContainText("24");
  await expect(rows.last()).toContainText("-138");
  await expect(page.locator(".plan-chart figcaption")).toContainText("Day 28 -138");
  await expect(chart.locator("path[stroke-dasharray]").first()).toBeAttached();
  // Probe the first plotted day inside the left grid edge, separate from the table and caption.
  await chart.hover({ position: { x: 58, y: 90 } });
  await expect(chart).toContainText("Baseline net 135/2");
  await page.mouse.move(0, 0);
  await setTheme(page, "Dark");
  await shot(page, "desktop-dark");
  await shot(page, "baseline");
  await page.getByText("Calculation breakdown").press("Enter");
  await shot(page, "recommendation");
  await page.getByText("Calculation breakdown").click();
  await setTheme(page, "Light");
  await shot(page, "desktop-light");
  const initial = await page.request.get(api + "exposure" + setup.key);
  await page.getByLabel("Name A").fill("Supply delay");
  await page.getByLabel("Demand change (%)").fill("20");
  await page.getByLabel("Delivery to delay").selectOption(delivery);
  await page.getByLabel("Delay (days)").fill("5");
  await button(page, "Copy suggestion · 24 each").click();
  await button(page, "Add scenario").click();
  await page.getByLabel("Demand change (%)").nth(1).fill("-100");
  await button(page, "Add scenario").click();
  await page.getByLabel("Demand change (%)").nth(2).fill("-50");
  await expect(button(page, "Add scenario")).toBeDisabled();
  const session = browserName === "chromium" ? await page.context().newCDPSession(page) : null;
  const heapBefore = (await session?.send("Runtime.getHeapUsage"))?.usedSize;
  const sent = Date.now();
  const compared = page.waitForResponse(r => r.url().includes(api + "simulations"));
  await button(page, "Compare scenarios").click();
  const server = await compared;
  const received = Date.now();
  expect(server.status()).toBe(200);
  await expect(page.getByRole("region", { name: "Comparison results" })).toContainText("-808/5");
  const applied = Date.now();
  await expect(rows).toHaveCount(56);
  await expect(rows.nth(55)).toContainText("-808/5");
  await expect(page.locator(".plan-chart figcaption")).toContainText("Day 28 -808/5");
  const comparison = page.getByRole("region", { name: "Comparison results" });
  await expect(comparison).toContainText(day(3) + " → " + day(8));
  await expect(comparison).toContainText("What-if " + day(4));
  await expect(rows.nth(55)).toContainText("Conditional");
  await shot(page, "negative");
  await page.getByLabel("Chart comparison").selectOption("-1");
  await expect(rows).toHaveCount(112);
  await shot(page, "comparison");
  await page.getByLabel("Chart comparison").selectOption("0");
  await expect(rows).toHaveCount(28);
  await page.getByLabel("Chart comparison").selectOption("1");
  await setTheme(page, "System", "dark");
  for (const width of [1024, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 850 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    await expect(chart).toBeVisible();
    const crumb = await page.locator(".breadcrumb [aria-current]").boundingBox();
    const controls = await page.locator(".topbar-actions").boundingBox();
    expect(crumb && controls && crumb.x + crumb.width <= controls.x + 1).toBe(true);
    await expect.poll(() => rows.first().locator("th").evaluate(el => el.clientHeight)).toBeLessThan(60);
    const firstColumn = page.locator(".plan-scroll tbody tr:first-child th");
    expect(await firstColumn.evaluateAll(cells => cells.every(cell => cell.clientWidth >= 100))).toBe(true);
    if (width === 390) await shot(page, "mobile-dark");
  }
  await setTheme(page, "Light");
  await shot(page, "mobile-light");
  const mobile = Date.now();
  await button(page, "Remove scenario C").press("Enter");
  await expect(rows).toHaveCount(28);
  await button(page, "Compare scenarios").press("Enter");
  await expect(rows).toHaveCount(56);
  const mobileDone = Date.now();
  await button(page, "Reset to baseline").press("Enter");
  await expect(rows).toHaveCount(28);
  await expect(page.getByLabel("Demand change (%)")).toHaveValue("0");
  expect(await (await page.request.get(api + "exposure" + setup.key)).json()).toEqual(await initial.json());
  expect(operations.filter(r => !r.startsWith("GET") && !r.includes("replenishment/"))).toEqual([]);
  const heapAfter = (await session?.send("Runtime.getHeapUsage"))?.usedSize;
  await session?.detach();
  await expect(chart).toHaveCount(1);
  console.log({ heapBefore, heapAfter, entry: selected-entry, selection: loaded-selected, chart: plotted-render, roundtrip: received-sent,
    applied: applied-received, mobile: mobileDone-mobile, operations });
});

test("strict reservations, conflicting approval, exact zero, request safeguards and supplier deactivation", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const setup = await fixture(page, 238);
  await setup.approve(0, true);
  await page.goto(path + setup.key);
  await expect(page.getByText(/Strict mode blocks planning/)).toBeVisible();
  await expect(page.locator(".plan-chart")).toHaveCount(0);
  await button(page, "Planning policy").click();
  await button(page, "Review policy").click();
  await setup.approve(1);
  const conflict = page.waitForResponse(r => r.request().method() === "PUT");
  await button(page, "Approve policy").click();
  expect((await conflict).status()).toBe(409);
  await expect(page.getByText(/Approval conflict/)).toBeVisible();
  await expect(page.getByText("No order needed", { exact: true }).first()).toBeVisible();
  const last = page.locator("#coverage-days tbody tr").last();
  await expect(last.locator("td").nth(4)).toHaveText("0");
  await expect(last).not.toContainText("Deficit");
  const endpoint = api + "simulations" + setup.key;
  const data = { planning_date: day(0), policy_revision: 2, scenarios: [{ demand_change_percent: 0 }] };
  for (const [status, options] of [
    [403, { data, headers: { Origin: "https://untrusted.invalid" } }],
    [413, { data: { padding: "x".repeat(8200) }, headers }],
    [422, { data: { ...data, scenarios: [{ demand_change_percent: 101 }] }, headers }],
    [409, { data: { ...data, policy_revision: 1 }, headers }],
  ] as const) {
    const res = await page.request.post(endpoint, options);
    expect(res.status()).toBe(status);
    expect(res.headers()["cache-control"]).toContain("no-store");
  }
  expect((await page.request.post(catalogPath + "suppliers/" + setup.vendor + "/archive", { headers })).status()).toBe(200);
  await button(page, "Refresh").click();
  await expect(page.getByText(/supplier is inactive/)).toBeVisible();
  await expect(page.locator(".plan-chart")).toHaveCount(0);
  await expect(page.getByText("Withheld")).toBeVisible();
});

test("inventory details deep link, overdue delivery and archived product", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const setup = await fixture(page);
  await setup.approve(0);
  await setup.delivery(-1);
  await page.goto(inventoryPath);
  await action(page, "Precision bearing 6204", "View details", true);
  const detail = dialog(page, "Precision bearing 6204");
  await detail.getByText("28-day stock coverage").press("Enter");
  await detail.getByRole("link", { name: "Open Replenishment Intelligence" }).click();
  await expect(page).toHaveURL(path + setup.key);
  await expect(page.getByText("Review overdue deliveries.")).toBeVisible();
  await expect(page.getByText("Withheld")).toBeVisible();
  const archived = await create(page, "products", { name: "Old bearing", sku: "BRG-0", base_unit: "each", category_id: setup.category });
  expect((await page.request.post(catalogPath + "products/" + archived.id + "/archive", { headers, data: { acknowledge_unknown_stock: true } })).status()).toBe(200);
  await page.goto(path + "?product_id=" + archived.id);
  await expect(page.getByText("This product is archived.")).toBeVisible();
  await expect(page.locator(".plan-chart")).toHaveCount(0);
});

test("mobile policy focus and comparison refresh on changed receipts and revision", async ({ page, accountFor }) => {
  await page.setViewportSize({ width: 320, height: 700 });
  await login(page, await accountFor());
  const setup = await fixture(page);
  await setup.approve(0);
  await page.goto(path + setup.key);
  const policy = button(page, "Planning policy");
  await policy.press("Enter");
  const editor = dialog(page, "Planning policy");
  await expect(editor).toBeVisible();
  expect(await editor.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
  await page.keyboard.press("Escape");
  await expect(policy).toBeFocused();
  await expect(page.locator(".plan-chart figcaption")).toContainText("Day 28 -162");
  await setup.delivery(3);
  await button(page, "Compare scenarios").press("Enter");
  await expect(page.getByText(/Stock, sales estimates or deliveries changed/)).toBeVisible();
  await expect(page.locator(".plan-chart figcaption")).toContainText("Day 28 -138");
  await expect(page.getByRole("region", { name: "Comparison results" })).toBeVisible();
  await setup.approve(1);
  await button(page, "Compare scenarios").press("Enter");
  await expect(page.getByText(/Policy or date changed/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Comparison results" })).toHaveCount(0);
  await expect(page.locator("#coverage-days tbody tr")).toHaveCount(28);
});
