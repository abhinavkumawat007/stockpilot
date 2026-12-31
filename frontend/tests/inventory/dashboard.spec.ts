import { expect, type Page } from "@playwright/test";
import { siteOrigin } from "../auth/provider";
import { action, button, capture, catalogPath, create, dialog, inventoryPath, login, row, setTheme, test } from "./fixture";

const endpoint = catalogPath + "dashboard/overview";
const headers = { Origin: siteOrigin };
const metric = (page: Page, name: string) => page.getByRole("article", { name, exact: true });
const activity = (page: Page) => page.getByRole("article", { name: "Recent inventory activity" });

async function captureDashboard(page: Page, name: string) {
  await expect(page.getByRole("status", { name: "FastAPI", exact: true })).toHaveText("Connected");
  await expect(page.getByRole("status", { name: "PostgreSQL", exact: true })).toHaveText("Connected");
  await capture(page, name);
}

async function refreshOverview(page: Page) {
  await page.goto("/dashboard");
  await expect(page.getByText("Current snapshot", { exact: true })).toBeVisible();
}

async function post(page: Page, path: string, data?: object, status = 201) {
  const response = await page.request.post(catalogPath + path, { headers, data });
  expect(response.status()).toBe(status);
  return await response.json();
}

test("workspace guide offers keyboard-accessible setup without prerequisites", async ({ page, accountFor, browserName }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await login(page, await accountFor());
  const guide = page.getByRole("region", { name: "Workspace setup" });
  const toggle = guide.locator("summary");
  await expect(guide.getByRole("link", { name: /Start with a category/ })).toHaveAttribute("href", inventoryPath);
  await toggle.press("Enter");
  // macOS WebKit uses Option+Tab to include links in native focus traversal.
  await page.keyboard.press(browserName === "webkit" && process.platform === "darwin" ? "Alt+Tab" : "Tab");
  await expect(guide.getByRole("link", { name: /Manage inventory/ })).toBeFocused();
  const links = guide.getByRole("list").getByRole("link");
  await expect(links).toHaveCount(6);
  for (const [i, path] of ["inventory", "suppliers", "purchase-orders", "sales", "forecasts", "replenishment"].entries()) {
    await expect(links.nth(i)).toHaveAttribute("href", "/dashboard/" + path);
  }
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({ width, height: 820 });
    for (const theme of ["Light", "Dark"] as const) {
      await setTheme(page, theme);
      await expect(links.last()).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    }
  }
  await links.first().press("Enter");
  await expect(page).toHaveURL(inventoryPath);
  await expect(page.getByText("No products yet")).toBeVisible();
});

test("operational dashboard follows committed inventory and purchase order changes", async ({ page, accountFor }) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (/hydration|did not match/i.test(message.text())) errors.push(message.text()); });
  await login(page, await accountFor());
  await expect(page.getByText("No products in this catalog.")).toBeVisible();
  await expect(metric(page, "Products").locator(".metric")).toContainText("0");
  await expect(metric(page, "Stock on hand").locator(".metric")).toContainText("0");
  await expect(activity(page)).toContainText("No movement history");
  await setTheme(page, "Dark");
  await captureDashboard(page, "dashboard-empty-dark");

  const category = await create(page, "categories", { name: "Fasteners" });
  await page.goto(inventoryPath);
  await button(page, "Add product").click();
  const form = dialog(page, "Add product");
  await form.getByLabel("Product name").fill("Steel washer");
  await form.getByLabel("SKU").fill("WASHER-56");
  await form.getByLabel("Category").selectOption(category.id);
  await form.getByLabel("Base unit").fill("each");
  await form.getByLabel("Reorder threshold").fill("4");
  const createResponse = page.waitForResponse((r) => r.url().endsWith(catalogPath + "products") && r.status() === 201);
  await button(page, "Save product").click();
  const product = await (await createResponse).json() as { id: string };
  await expect(row(page, "WASHER-56")).toBeVisible();
  await refreshOverview(page);
  await expect(metric(page, "Products").locator(".metric")).toContainText("1");
  await expect(metric(page, "Stock on hand")).toHaveAttribute("data-missing", "true");
  await expect(page.getByRole("link", { name: /Review unknown stock · 1 product/ })).toBeVisible();
  await expect(metric(page, "Low stock")).toHaveAttribute("data-missing", "true");
  await expect(page.getByRole("article", { name: "Inventory health" })).toContainText("Unknown");

  await page.goto(inventoryPath);
  await action(page, "Steel washer", "Initialize stock");
  const opening = dialog(page, "Initialize stock");
  await opening.getByLabel("Opening quantity").fill("10");
  await opening.getByLabel("Reason").fill("Opening count verified");
  await button(page, "Confirm opening stock").click();
  await expect(opening).toHaveCount(0);
  await refreshOverview(page);
  await expect(metric(page, "Stock on hand").locator(".metric")).toContainText("10 each");
  await expect(page.locator(".health-legend").getByText("100%")).toBeVisible();
  await expect(activity(page)).toContainText("Opening stock");
  await expect(page.locator(".setup-next")).toHaveCount(0);

  await page.goto(inventoryPath);
  await action(page, "Steel washer", "Ship stock");
  await dialog(page, "Ship stock").getByLabel("Quantity", { exact: true }).fill("6");
  await button(page, "Confirm shipment").click();
  await expect(dialog(page, "Ship stock")).toHaveCount(0);
  await refreshOverview(page);
  await expect(metric(page, "Low stock").locator(".metric")).toContainText("1");
  await expect(metric(page, "Stock on hand").locator(".metric")).toContainText("4 each");

  const supplier = await post(page, "suppliers", { name: "Fixture supply" });
  const order = await post(page, "purchase-orders", {
    supplier_id: supplier.id, reference: "PO-OVERVIEW-56", currency: "USD", order_date: "2025-12-01",
    items: [{ product_id: product.id, ordered_quantity: 5, unit_cost: "1.1250" }],
  });
  await post(page, `purchase-orders/${order.id}/submit`, undefined, 200);
  await refreshOverview(page);
  await expect(metric(page, "Open orders").locator(".metric")).toContainText("1");
  await expect(metric(page, "Stock on hand").locator(".metric")).toContainText("4 each");
  await page.goto("/dashboard/purchase-orders");
  await button(page, "PO-OVERVIEW-56").click();
  await button(page, "Receive delivery").click();
  await dialog(page, "Receive delivery").getByLabel("Quantity received for WASHER-56").fill("2");
  await dialog(page, "Receive delivery").getByLabel("Delivery reference").fill("PACK-56-A");
  await button(page, "Confirm delivery").click();
  await expect(dialog(page, "Receive delivery")).toHaveCount(0);
  await refreshOverview(page);
  await expect(metric(page, "Open orders").locator(".metric")).toContainText("1");
  await expect(metric(page, "Stock on hand").locator(".metric")).toContainText("6 each");
  await expect(metric(page, "Low stock").locator(".metric")).toContainText("0");
  await expect(activity(page)).toContainText("PO-OVERVIEW-56");
  await captureDashboard(page, "dashboard-partial-order-dark");

  await post(page, `purchase-orders/${order.id}/receipts`, {
    idempotency_key: crypto.randomUUID(), reference: "PACK-56-B",
    items: [{ order_item_id: order.items[0].id, quantity: 3 }],
  });
  await button(page, "Refresh overview").click();
  await expect(metric(page, "Open orders").locator(".metric")).toContainText("0");
  await expect(metric(page, "Stock on hand").locator(".metric")).toContainText("9 each");

  const second = await create(page, "products", { category_id: category.id, name: "Lubricant", sku: "LUBE-56", base_unit: "litre" });
  await button(page, "Refresh overview").click();
  await expect(metric(page, "Products").locator(".metric")).toContainText("2");
  await expect(metric(page, "Stock on hand")).toContainText("1 of 2 balances recorded");
  await expect(metric(page, "Stock on hand").locator(".metric")).toContainText("By unit");
  await post(page, `products/${second.id}/opening-stock`, { quantity: 7, reason: "Opening stock counted", idempotency_key: crypto.randomUUID() });
  await page.reload();
  await expect(metric(page, "Stock on hand")).toContainText("2 of 2 balances recorded");
  await metric(page, "Stock on hand").getByText("Unit totals").click();
  await expect(metric(page, "Stock on hand").locator("dl")).toContainText("litre");
  await expect(metric(page, "Stock on hand").locator("dl")).toContainText("7");
  await expect(page.getByText("Forecasts by product")).toBeVisible();
  await expect(page.getByText("Risk not assessed")).toBeVisible();
  await expect(page.getByText("Product reorder planning")).toBeVisible();
  for (const theme of ["Dark", "Light"] as const) {
    await setTheme(page, theme);
    await captureDashboard(page, `dashboard-populated-${theme.toLowerCase()}`);
    await page.setViewportSize({ width: 320, height: 760 });
    await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBe(320);
    await captureDashboard(page, `dashboard-mobile-${theme.toLowerCase()}`);
    await page.setViewportSize({ width: 1440, height: 960 });
  }
  await activity(page).getByRole("link", { name: "View history" }).press("Enter");
  await expect(page.getByRole("tab", { name: "History" })).toHaveAttribute("aria-selected", "true");
  await expect(row(page, "PACK-56-B")).toBeVisible();
  expect(errors).toEqual([]);
});

test("overview handles errors, retries and session changes", async ({ page, accountFor }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await login(page, await accountFor());
  await expect(page.getByText("Current snapshot", { exact: true })).toBeVisible();
  const category = await create(page, "categories", { name: "Fixture" });
  await create(page, "products", { category_id: category.id, name: "Private stock", sku: "PRIVATE-56", base_unit: "each" });
  await button(page, "Refresh overview").click();
  await expect(metric(page, "Products").locator(".metric")).toContainText("1");

  await page.route("**/api/inventory/dashboard/overview", (route) => route.fulfill({
    status: 503, json: { detail: "Fixture overview failure" },
  }));
  await button(page, "Refresh overview").press("Enter");
  await expect(metric(page, "Products")).toHaveAttribute("data-state", "error");
  await expect(page.getByRole("region", { name: "Workspace setup" })).toHaveCount(0);
  await expect(page.getByText("Fixture overview failure").first()).toBeVisible();
  await page.unroute("**/api/inventory/dashboard/overview");
  await button(page, "Refresh overview").click();
  await expect(metric(page, "Products").locator(".metric")).toContainText("1");

  let deliverOld!: () => void;
  let oldStarted!: () => void;
  const waiting = new Promise<void>((resolve) => { deliverOld = resolve; });
  const started = new Promise<void>((resolve) => { oldStarted = resolve; });
  const delayed = async (route: import("@playwright/test").Route) => {
    const oldResponse = await route.fetch();
    oldStarted();
    await waiting;
    await route.fulfill({ response: oldResponse }).catch(() => {});
  };
  await page.route("**/api/inventory/dashboard/overview", delayed);
  await button(page, "Refresh overview").click();
  await started;
  try {
    await create(page, "products", { category_id: category.id, name: "Another product", sku: "PRIVATE-56-B", base_unit: "each" });
    await page.unroute("**/api/inventory/dashboard/overview", delayed);
    await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
    await expect(metric(page, "Products").locator(".metric")).toContainText("2");
  } finally {
    deliverOld();
  }
  await expect(metric(page, "Products").locator(".metric")).toContainText("2");

  const result = await page.request.get(endpoint);
  expect(result.headers()["cache-control"]).toContain("no-store");
  await page.context().clearCookies();
  await button(page, "Refresh overview").click();
  await expect(page).toHaveURL(/\/login/);
  await login(page, await accountFor());
  await expect(metric(page, "Products").locator(".metric")).toContainText("0");
  await expect(activity(page)).toContainText("No movement history");
});

test("dashboard overview tolerates a delayed cold-start response past 8 seconds", async ({ page, accountFor }) => {
  const account = await accountFor();
  await login(page, account);
  await expect(page.getByText("Current snapshot", { exact: true })).toBeVisible();

  await page.route("**/api/inventory/dashboard/overview", async (route) => {
    const response = await route.fetch();
    await new Promise((resolve) => setTimeout(resolve, 9500));
    await route.fulfill({ response });
  });
  await button(page, "Refresh overview").click();
  await expect(page.getByText(/Waking up the backend/)).toBeVisible({ timeout: 7000 });
  await expect(page.getByText("Current snapshot", { exact: true })).toBeVisible({ timeout: 15000 });
  await expect(page.getByText("Overview unavailable")).toHaveCount(0);
  await expect(metric(page, "Products").locator(".metric")).toContainText("0");
  await page.unroute("**/api/inventory/dashboard/overview");
});
