import { expect, type Page } from "@playwright/test";
import { siteOrigin } from "../auth/provider";
import { action, button, capture, catalogPath, create, dialog, inventoryPath, login, row, setTheme, test } from "./fixture";

const productName = "Steel collar";
const sku = "COLLAR-51";
const productRow = (page: Page) => row(page, sku);
const headers = { Origin: siteOrigin };

async function newProduct(page: Page) {
  const category = await create(page, "categories", { name: "Machined parts" });
  await page.goto(inventoryPath);
  await button(page, "Add product").click();
  const form = dialog(page, "Add product");
  await form.getByLabel("Product name").fill(productName);
  await form.getByLabel("SKU").fill(sku);
  await form.getByLabel("Category").selectOption(category.id);
  await form.getByLabel("Base unit").fill("each");
  const created = page.waitForResponse((res) => res.url().endsWith(catalogPath + "products") && res.status() === 201);
  await button(page, "Save product").click();
  const product = await (await created).json() as { id: string };
  await expect(productRow(page)).toBeVisible();
  return product.id;
}

async function fillOpening(page: Page, quantity: string) {
  await action(page, productName, "Initialize stock");
  const form = dialog(page, "Initialize stock");
  await expect(form).toContainText("Unknown");
  await form.getByLabel("Opening quantity").fill(quantity);
  await form.getByLabel("Reason").fill("Opening shelf count verified");
  await button(page, "Confirm opening stock").click();
  await expect(form).toHaveCount(0);
}

test("opening zero and stock operations persist with an auditable history", async ({ page, accountFor }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (/hydration|did not match/i.test(message.text())) errors.push(message.text()); });
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await login(page, await accountFor());
  const id = await newProduct(page);
  await expect(productRow(page)).toContainText("Unknown");
  await setTheme(page, "Dark");
  await fillOpening(page, "0");
  await expect(productRow(page)).toContainText("Out of stock");
  const fractional = await page.request.post(catalogPath + `products/${id}/movements`, {
    headers: { ...headers, "Content-Type": "application/json" },
    data: `{"movement_type":"received","quantity_delta":9007199254740990.5,"idempotency_key":"${crypto.randomUUID()}"}`,
  });
  expect(fractional.status()).toBe(422);

  await action(page, productName, "Receive stock");
  const receipt = dialog(page, "Receive stock");
  await receipt.getByLabel("Quantity", { exact: true }).fill("24");
  await receipt.getByLabel("Transaction reference").fill("RCPT-54");
  await receipt.getByLabel("Notes").fill("Counted at the receiving bay");
  await expect(receipt).toContainText("Estimated resulting stock");
  await expect(receipt).toContainText("24");
  await capture(page, "receive-stock-dark");
  await button(page, "Confirm receipt").click();
  await expect(productRow(page).getByRole("cell", { name: "24", exact: true })).toBeVisible();

  await setTheme(page, "Light");
  await action(page, productName, "Ship stock");
  const shipment = dialog(page, "Ship stock");
  await shipment.getByLabel("Quantity", { exact: true }).fill("25");
  await button(page, "Confirm shipment").click();
  await expect(shipment.getByRole("alert")).toContainText("Insufficient stock");
  await shipment.getByLabel("Quantity", { exact: true }).fill("8");
  await shipment.getByLabel("Transaction reference").fill("SHIP-54");
  await capture(page, "ship-stock-light");
  await button(page, "Confirm shipment").click();
  await expect(productRow(page).getByRole("cell", { name: "16", exact: true })).toBeVisible();

  await action(page, productName, "Adjust stock");
  const adjustment = dialog(page, "Adjust stock");
  await adjustment.getByLabel("Signed correction").fill("-2");
  await button(page, "Confirm adjustment").click();
  await expect(adjustment.getByLabel("Reason")).toBeFocused();
  await expect(adjustment.getByLabel("Reason")).toHaveAttribute("aria-invalid", "true");
  await adjustment.getByLabel("Reason").fill("Removed two damaged collars");
  await capture(page, "adjust-stock-light");
  await button(page, "Confirm adjustment").click();
  await expect(productRow(page).getByRole("cell", { name: "14", exact: true })).toBeVisible();

  await page.reload();
  await expect(productRow(page).getByRole("cell", { name: "14", exact: true })).toBeVisible();
  await action(page, productName, "View details", true);
  const details = dialog(page, productName);
  await expect(details.getByText("14", { exact: true })).toBeVisible();
  await capture(page, "product-details-light");
  await details.getByRole("button", { name: "View stock history" }).press("Enter");
  const historyTab = page.getByRole("tab", { name: "History", exact: true });
  await expect(historyTab).toBeFocused();
  await expect(page.getByText(`Movements for ${productName} · ${sku}`)).toBeVisible();
  await expect(page.getByText("1–4 of 4 rows")).toBeVisible();
  await expect(page.getByRole("row").nth(1)).toContainText("Adjusted");
  await setTheme(page, "Dark");
  await capture(page, "transaction-history-dark");
  await page.getByLabel("Movement type", { exact: true }).selectOption("adjusted");
  await expect(page.getByText("1–1 of 1 rows")).toBeVisible();
  await page.getByRole("button", { name: `View movement details for ${sku}` }).click();
  await expect(dialog(page, "Movement details")).toContainText("Removed two damaged collars");
  await expect(dialog(page, "Movement details")).toContainText("UTC");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: `View movement details for ${sku}` })).toBeFocused();
  await button(page, "Show all products").click();
  await expect(page.getByText("1–4 of 4 rows")).toBeVisible();
  await page.getByLabel("Search product or SKU").fill(sku);
  const response = await page.request.get(catalogPath + `products/${id}/movements`);
  const day = (await response.json()).items[0].occurred_at.slice(0, 10);
  await page.getByLabel("Start date (UTC)").fill(day);
  await page.getByLabel("End date (UTC)").fill(day);
  await expect(page.getByText("1–4 of 4 rows")).toBeVisible();
  await page.getByLabel("End date (UTC)").fill("2020-01-01");
  await expect(page.getByText("Enter a valid UTC date range")).toBeVisible();
  expect(errors).toEqual([]);
});

test("an unconfirmed receipt retries with the original key and posts once", async ({ page, accountFor }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await login(page, await accountFor());
  const id = await newProduct(page);
  await fillOpening(page, "4");
  await expect(productRow(page).getByRole("cell", { name: "4", exact: true })).toBeVisible();
  const path = catalogPath + `products/${id}/movements`;
  const endpoint = (url: URL) => url.pathname === path;
  let firstKey = "";
  await page.route(endpoint, async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    firstKey = route.request().postDataJSON().idempotency_key;
    const committed = await route.fetch();
    expect(committed.status()).toBe(201);
    await route.abort("connectionfailed");
  }, { times: 1 });
  await action(page, productName, "Receive stock");
  let receipt = dialog(page, "Receive stock");
  await receipt.getByLabel("Quantity", { exact: true }).fill("3");
  await button(page, "Confirm receipt").click();
  await expect(receipt.getByRole("alert")).toContainText("result is unconfirmed");
  await expect(receipt.getByLabel("Quantity", { exact: true })).not.toBeEditable();
  await expect.poll(async () => (await (await page.request.get(path)).json()).total).toBe(2);

  await receipt.getByRole("button", { name: "Close", exact: true }).last().click();
  await expect(receipt).toHaveCount(0);
  await expect(productRow(page).getByRole("cell", { name: "7", exact: true })).toBeVisible();

  // A reload removes the component ref. Reentering the same request uses the stored fingerprint.
  await page.reload();
  await expect(productRow(page).getByRole("cell", { name: "7", exact: true })).toBeVisible();
  await action(page, productName, "Receive stock");
  receipt = dialog(page, "Receive stock");
  await receipt.getByLabel("Quantity", { exact: true }).fill("3");
  const replay = page.waitForRequest((request) => request.method() === "POST" && request.url().endsWith(path));
  await button(page, "Confirm receipt").dblclick();
  expect((await replay).postDataJSON().idempotency_key).toBe(firstKey);
  expect(firstKey).toBeTruthy();
  await expect(receipt).toHaveCount(0);
  await expect(productRow(page).getByRole("cell", { name: "7", exact: true })).toBeVisible();
  expect((await (await page.request.get(path)).json()).total).toBe(2);
  expect((await (await page.request.get(catalogPath + "products/" + id)).json()).on_hand).toBe(7);
});

test("mobile stock actions fit at 320px and history stays workspace scoped", async ({ page, accountFor }) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await login(page, await accountFor());
  const id = await newProduct(page);
  await setTheme(page, "System", "dark");
  await fillOpening(page, "10");
  await action(page, productName, "Receive stock");
  const receipt = dialog(page, "Receive stock");
  await receipt.getByLabel("Quantity", { exact: true }).fill("6");
  await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBe(320);
  await capture(page, "mobile-receipt-dark");
  await button(page, "Confirm receipt").click({ trial: true });
  await page.keyboard.press("Escape");
  await expect(button(page, "Actions for " + productName)).toBeFocused();
  await setTheme(page, "Light");
  await page.getByRole("tab", { name: "History" }).click();
  await expect(page.getByText("1–1 of 1 rows")).toBeVisible();
  await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBe(320);
  while (await button(page, "Dismiss notification").count()) await button(page, "Dismiss notification").first().click();
  await capture(page, "mobile-history-light");

  const list = await page.request.get(catalogPath + "movements");
  expect(list.headers()["cache-control"]).toContain("private, no-store");
  const movement = (await list.json()).items[0].id;
  const path = catalogPath + `products/${id}/movements`;
  const payload = { movement_type: "received", quantity_delta: 1, idempotency_key: crypto.randomUUID() };
  expect((await page.request.post(path, { headers: { Origin: "https://other.example" }, data: payload })).status()).toBe(403);
  await page.context().clearCookies();
  expect((await page.request.get(catalogPath + "movements")).status()).toBe(401);
  await login(page, await accountFor());
  expect((await page.request.get(catalogPath + "movements/" + movement)).status()).toBe(404);
  expect((await page.request.get(path)).status()).toBe(404);
  expect((await page.request.post(path, { headers, data: payload })).status()).toBe(404);
  await page.goto(inventoryPath);
  await expect(page.getByText("No products yet")).toBeVisible();
});
