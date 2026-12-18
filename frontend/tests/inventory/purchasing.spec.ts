import { expect, type Page } from "@playwright/test";
import { siteOrigin } from "../auth/provider";
import { button, capture, catalogPath, create, dialog, login, row, setTheme, test } from "./fixture";

const ordersPath = "/dashboard/purchase-orders";
const headers = { Origin: siteOrigin };

async function catalogProduct(page: Page, categoryId: string, sku: string, name: string) {
  const product = await create(page, "products", { category_id: categoryId, sku, name, base_unit: "each" });
  const opened = await page.request.post(catalogPath + `products/${product.id}/opening-stock`, {
    headers, data: { quantity: 0, reason: "Counted fixture stock", idempotency_key: crypto.randomUUID() },
  });
  expect(opened.status()).toBe(201);
  return product;
}

async function apiPost(page: Page, path: string, data: object) {
  const response = await page.request.post(catalogPath + path, { headers, data });
  expect(response.status()).toBe(201);
  return await response.json() as { id: string };
}

async function openOrder(page: Page, reference: string) {
  await page.goto(ordersPath);
  await button(page, reference).click();
  await expect(page.getByRole("heading", { name: reference, exact: true })).toBeVisible();
}

async function postDelivery(page: Page, amounts: Record<string, string>, reference: string) {
  await button(page, "Receive delivery").click();
  const form = dialog(page, "Receive delivery");
  await form.getByLabel("Delivery reference").fill(reference);
  for (const [sku, quantity] of Object.entries(amounts)) await form.getByLabel("Quantity received for " + sku).fill(quantity);
  await button(page, "Confirm delivery").click();
  await expect(form).toHaveCount(0);
}

test("supplier terms and partial purchasing deliveries update stock and retain history", async ({ page, accountFor }) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (/hydration|did not match/i.test(message.text())) errors.push(message.text()); });
  await login(page, await accountFor());
  const group = await create(page, "categories", { name: "Machined parts" });
  const first = await catalogProduct(page, group.id, "RING-01", "Steel ring");
  const second = await catalogProduct(page, group.id, "CAP-01", "Valve cap");
  await page.getByRole("link", { name: "Suppliers", exact: true }).click();
  await setTheme(page, "Dark");
  await button(page, "Add supplier").press("Enter");
  const supplierForm = dialog(page, "Add supplier");
  await supplierForm.getByLabel("Supplier name").fill("Summit Machining");
  await supplierForm.getByLabel("Contact name").fill("Order desk");
  await supplierForm.getByLabel("Email", { exact: true }).fill("orders@example.test");
  await button(page, "Save supplier").click();
  await expect(page.getByRole("heading", { name: "Summit Machining" })).toBeVisible();
  await button(page, "Associate product").click();
  const terms = dialog(page, "Associate product");
  await terms.getByLabel("Product", { exact: true }).selectOption(first.id);
  await terms.getByLabel("Lead time in days").fill("8");
  await terms.getByLabel("Minimum order quantity").fill("2");
  await terms.getByLabel("Purchasing unit cost").fill("2.1250");
  await terms.getByLabel("Currency").fill("USD");
  await button(page, "Save product terms").click();
  await expect(row(page, "RING-01")).toContainText("8 days");
  await expect(row(page, "RING-01")).toContainText("USD 2.1250");
  await capture(page, "supplier-terms-dark");
  await button(page, "All suppliers").click();
  await page.getByLabel("Search rows").fill("summit");
  await expect(button(page, "Summit Machining")).toBeVisible();

  await page.getByRole("link", { name: "Purchase Orders", exact: true }).click();
  await setTheme(page, "Light");
  await button(page, "Create purchase order").click();
  const draft = dialog(page, "Create purchase order");
  await draft.getByLabel("Supplier", { exact: true }).selectOption({ label: "Summit Machining" });
  await draft.getByLabel("Order reference").fill("PO-BROWSER-55");
  await draft.getByLabel("Currency").fill("USD");
  const line1 = draft.getByRole("group", { name: "Line 1" });
  await line1.getByLabel("Product").selectOption(first.id);
  await line1.getByLabel("Ordered quantity").fill("4");
  await line1.getByLabel("Unit cost").fill("2.1250");
  await button(page, "Add line").click();
  const line2 = draft.getByRole("group", { name: "Line 2" });
  await line2.getByLabel("Product").selectOption(second.id);
  await line2.getByLabel("Ordered quantity").fill("3");
  await line2.getByLabel("Unit cost").fill("0.1234");
  await expect(draft).toContainText("USD 8.8702");
  await capture(page, "draft-order-light");
  await button(page, "Save draft").click();
  await expect(page.getByRole("heading", { name: "PO-BROWSER-55" })).toBeVisible();
  await button(page, "Edit draft").click();
  await dialog(page, "Edit purchase order").getByLabel("Notes").fill("First order from the test supplier");
  await button(page, "Save draft").click();
  await expect(page.getByText("First order from the test supplier")).toBeVisible();
  await button(page, "Submit order").click();
  await dialog(page, "Submit purchase order").getByRole("button", { name: "Submit purchase order" }).click();
  await expect(button(page, "Receive delivery")).toBeVisible();
  const before = await page.request.get(catalogPath + "products/" + first.id);
  expect((await before.json()).on_hand).toBe(0);

  await button(page, "Receive delivery").click();
  const tooMuch = dialog(page, "Receive delivery");
  await tooMuch.getByLabel("Quantity received for RING-01").fill("5");
  await button(page, "Confirm delivery").click();
  await expect(tooMuch.getByRole("alert")).toContainText("Delivery exceeds the outstanding order quantity");
  await tooMuch.getByLabel("Quantity received for RING-01").fill("2");
  await tooMuch.getByLabel("Delivery reference").fill("PACK-55-A");
  await capture(page, "purchase-receive-light");
  await button(page, "Confirm delivery").click();
  await expect(page.getByRole("heading", { name: "Receipt history" })).toBeVisible();
  await expect(row(page, "PACK-55-A")).toContainText("Partially received");
  await page.getByRole("link", { name: "Inventory", exact: true }).click();
  await expect(row(page, "RING-01").getByRole("cell", { name: "2", exact: true })).toBeVisible();
  await openOrder(page, "PO-BROWSER-55");
  await postDelivery(page, { "RING-01": "2", "CAP-01": "3" }, "PACK-55-B");
  await expect(row(page, "PACK-55-B")).toContainText("Received");
  await expect(button(page, "Receive delivery")).toHaveCount(0);
  await openOrder(page, "PO-BROWSER-55");
  await expect(row(page, "PACK-55-A")).toBeVisible();
  await expect(row(page, "PACK-55-B")).toBeVisible();
  await capture(page, "purchase-order-history-light");
  await row(page, "PACK-55-B").getByRole("button", { name: "View receipt" }).click();
  await expect(dialog(page, "Receipt details")).toContainText("Stock movement");
  await page.keyboard.press("Escape");
  await expect(row(page, "PACK-55-B").getByRole("button", { name: "View receipt" })).toBeFocused();
  await page.getByRole("link", { name: "Inventory", exact: true }).click();
  await expect(row(page, "RING-01").getByRole("cell", { name: "4", exact: true })).toBeVisible();
  await expect(row(page, "CAP-01").getByRole("cell", { name: "3", exact: true })).toBeVisible();
  await page.getByRole("tab", { name: "History" }).click();
  await expect(row(page, "PACK-55-A")).toContainText("Received");
  await expect(page.getByText("PACK-55-B", { exact: true })).toHaveCount(2);
  expect(errors).toEqual([]);
});

test("mobile receiving replays a lost response and protects purchase records", async ({ page, accountFor }) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await login(page, await accountFor());
  const group = await create(page, "categories", { name: "Parts" });
  const item = await catalogProduct(page, group.id, "BOLT-01", "Fixture bolt");
  const supplier = await apiPost(page, "suppliers", { name: "Fixture supply" });
  const order = await apiPost(page, "purchase-orders", { supplier_id: supplier.id, reference: "PO-MOBILE-55",
    currency: "USD", order_date: "2025-12-01", items: [{ product_id: item.id, ordered_quantity: 2, unit_cost: "3.2500" }] });
  const scope = catalogPath + "purchase-orders/" + order.id;
  expect((await page.request.post(scope + "/submit", { headers })).status()).toBe(200);
  await button(page, "Open navigation").click();
  await page.getByRole("dialog").getByRole("link", { name: "Purchase Orders", exact: true }).click();
  await setTheme(page, "System", "dark");
  await button(page, "PO-MOBILE-55").click();
  await expect(page.getByText("No receipts yet")).toBeVisible();
  await button(page, "Receive delivery").press("Enter");
  const form = dialog(page, "Receive delivery");
  await form.getByLabel("Quantity received for BOLT-01").fill("2");
  await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBe(320);
  await capture(page, "purchase-receive-mobile-dark");

  const endpoint = (url: URL) => url.pathname === scope + "/receipts";
  let firstKey = "";
  await page.route(endpoint, async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    firstKey = route.request().postDataJSON().idempotency_key;
    expect((await route.fetch()).status()).toBe(201);
    await route.abort("connectionfailed");
  }, { times: 1 });
  await button(page, "Confirm delivery").click();
  await expect(form.getByRole("alert")).toContainText("Retry the same delivery");
  const retry = page.waitForRequest((request) => request.method() === "POST" && request.url().endsWith(scope + "/receipts"));
  await button(page, "Retry delivery").dblclick();
  expect((await retry).postDataJSON().idempotency_key).toBe(firstKey);
  expect(firstKey).toBeTruthy();
  await expect(form).toHaveCount(0);
  expect((await (await page.request.get(scope + "/receipts")).json()).total).toBe(1);
  expect((await (await page.request.get(catalogPath + "products/" + item.id)).json()).on_hand).toBe(2);

  expect((await page.request.post(scope + "/cancel", { headers: { Origin: "https://foreign.example" } })).status()).toBe(403);
  await page.context().clearCookies();
  expect((await page.request.get(scope)).status()).toBe(401);
  await login(page, await accountFor());
  expect((await page.request.get(scope)).status()).toBe(404);
  expect((await page.request.get(scope + "/receipts")).status()).toBe(404);
  expect((await page.request.get(catalogPath + "suppliers/" + supplier.id)).status()).toBe(404);
  expect((await page.request.post(scope + "/cancel", { headers })).status()).toBe(404);
});

test("purchase order actions wait for refresh and recover an unconfirmed delivery", async ({ page, accountFor }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await login(page, await accountFor());
  const group = await create(page, "categories", { name: "Refresh check" });
  const item = await catalogProduct(page, group.id, "REFRESH-57", "Fixture part");
  const supplier = await apiPost(page, "suppliers", { name: "Fixture supplier" });
  const order = await apiPost(page, "purchase-orders", { supplier_id: supplier.id, reference: "PO-REFRESH-57",
    currency: "USD", order_date: "2025-12-01", items: [{ product_id: item.id, ordered_quantity: 3, unit_cost: "1.1250" }] });
  const scope = catalogPath + "purchase-orders/" + order.id;
  expect((await page.request.post(scope + "/submit", { headers })).status()).toBe(200);
  await openOrder(page, "PO-REFRESH-57");

  let resume!: () => void;
  let started!: () => void;
  const waiting = new Promise<void>((resolve) => { resume = resolve; });
  const refreshing = new Promise<void>((resolve) => { started = resolve; });
  await page.route((url) => url.pathname === scope, async (route) => {
    const response = await route.fetch();
    started();
    await waiting;
    await route.fulfill({ response });
  }, { times: 1 });
  await postDelivery(page, { "REFRESH-57": "1" }, "PARTIAL-57");
  await refreshing;
  try {
    await expect(button(page, "Receive delivery")).toBeDisabled({ timeout: 2000 });
    await expect(button(page, "Cancel outstanding")).toBeDisabled();
  } finally {
    resume();
  }
  await expect(page.getByText("Partially received", { exact: true }).first()).toBeVisible();
  await expect(button(page, "Receive delivery")).toBeEnabled();

  await button(page, "Receive delivery").click();
  const form = dialog(page, "Receive delivery");
  await form.getByLabel("Quantity received for REFRESH-57").fill("2");
  await page.route((url) => url.pathname === scope + "/receipts", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    expect((await route.fetch()).status()).toBe(201);
    await route.abort("connectionfailed");
  }, { times: 1 });
  await button(page, "Confirm delivery").click();
  await expect(form.getByRole("alert")).toContainText("Retry the same delivery");
  await form.getByRole("button", { name: "Close", exact: true }).last().click();
  await expect(form).toHaveCount(0);
  await expect(button(page, "Receive delivery")).toHaveCount(0);
  expect((await (await page.request.get(scope)).json()).status).toBe("received");
  expect((await (await page.request.get(scope + "/receipts")).json()).total).toBe(2);
  expect((await (await page.request.get(catalogPath + "products/" + item.id)).json()).on_hand).toBe(3);
});
