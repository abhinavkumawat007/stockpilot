import { expect } from "@playwright/test";
import { siteOrigin } from "../auth/provider";
import { action, button, capture, catalogPath, create, dialog, inventoryPath, login, row, setTheme, test } from "./fixture";

test("catalog UI persists product and category changes against FastAPI", async ({ page, accountFor }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => { if (/hydration|did not match/i.test(message.text())) errors.push(message.text()); });
  await page.setViewportSize({ width: 1440, height: 950 });
  await login(page, await accountFor());
  await page.getByRole("link", { name: "Inventory", exact: true }).click();
  await expect(page).toHaveURL(inventoryPath);
  await expect(page.getByRole("heading", { name: "No products yet" })).toBeVisible();
  await setTheme(page, "Dark");
  await capture(page, "empty-dark");

  await button(page, "Go to categories").click();
  await expect(button(page, "Add category")).toBeFocused();
  await button(page, "Add category").press("Enter");
  await dialog(page, "Add category").getByLabel("Category name").fill("Hardware");
  await button(page, "Save category").click();
  await expect(row(page, "Hardware")).toBeVisible();
  await action(page, "Hardware", "Edit category", true);
  await dialog(page, "Edit category").getByLabel("Category name").fill("Industrial hardware");
  await button(page, "Save category").click();
  await expect(row(page, "Industrial hardware")).toBeVisible();
  await capture(page, "categories-dark");

  await page.getByRole("tab", { name: "Products" }).click();
  await button(page, "Add product").click();
  const add = dialog(page, "Add product");
  await add.getByLabel("Product name").fill("Steel fastener kit");
  await add.getByLabel("SKU").fill("KIT-100");
  await add.getByLabel("Category").selectOption({ label: "Industrial hardware" });
  await add.getByLabel("Base unit").fill("kit");
  await add.getByLabel("Unit cost").fill("6.12345");
  await add.getByLabel("Currency").fill("USD");
  await add.getByLabel("Reorder threshold").fill("4");
  await button(page, "Save product").click();
  await expect(add.getByLabel("Unit cost")).toHaveAttribute("aria-invalid", "true");
  await expect(add.getByLabel("Unit cost")).toBeFocused();
  await add.getByLabel("Unit cost").fill("6.1250");
  await expect(add.getByLabel("Unit cost")).not.toHaveAttribute("aria-invalid", "true");
  await capture(page, "add-product-dark");
  await button(page, "Save product").click();
  await expect(row(page, "KIT-100")).toContainText("USD 6.1250");
  await expect(row(page, "KIT-100").getByText("Unknown", { exact: true })).toHaveCount(2);
  await page.reload();
  await expect(row(page, "KIT-100")).toBeVisible();
  await setTheme(page, "Light");
  await capture(page, "products-light");

  const actionButton = button(page, "Actions for Steel fastener kit");
  await actionButton.click();
  await expect(actionButton).toHaveAttribute("aria-expanded", "true");
  await actionButton.click();
  await expect(actionButton).toHaveAttribute("aria-expanded", "false");
  const trigger = await action(page, "Steel fastener kit", "View details", true);
  await expect(dialog(page, "Steel fastener kit")).toContainText("KIT-100");
  await page.keyboard.press("Escape");
  await expect(page.locator(".dialog-overlay")).toHaveCount(0);
  await expect(trigger).toBeFocused();
  await action(page, "Steel fastener kit", "Edit product");
  const edit = dialog(page, "Edit product");
  await expect(edit.getByLabel("Base unit")).toBeEditable();
  await edit.getByLabel("Product name").fill("Steel fastener assortment");
  await capture(page, "edit-product-light");
  await button(page, "Save product").click();
  await expect(row(page, "KIT-100")).toContainText("Steel fastener assortment");

  await button(page, "Add product").click();
  await add.getByLabel("Product name").fill("Duplicate fixture");
  await add.getByLabel("SKU").fill("KIT-100");
  await add.getByLabel("Category").selectOption({ label: "Industrial hardware" });
  await add.getByLabel("Base unit").fill("kit");
  await button(page, "Save product").click();
  await expect(add.getByLabel("SKU")).toHaveAttribute("aria-invalid", "true");
  await button(page, "Cancel").click();

  await action(page, "Steel fastener assortment", "Archive product");
  const archiveDialog = dialog(page, "Archive product");
  const ackArchive = archiveDialog.getByRole("checkbox", { name: /unknown inventory balance/i });
  await expect(ackArchive).not.toBeChecked();
  await expect(button(page, "Archive")).toBeDisabled();
  await ackArchive.check();
  await button(page, "Archive").click();
  await expect(row(page, "KIT-100")).toContainText("Archived");
  await page.getByLabel("Filter by status").selectOption("active");
  await expect(page.getByText("No matching rows")).toBeVisible();
  await page.getByLabel("Filter by status").selectOption("archived");
  await action(page, "Steel fastener assortment", "Restore product");
  await button(page, "Restore").click();
  await expect(page.getByText("No matching rows")).toBeVisible();

  await page.getByRole("tab", { name: "Categories" }).click();
  await action(page, "Industrial hardware", "Delete category");
  await dialog(page, "Delete category").getByRole("button", { name: "Delete category" }).click();
  await expect(dialog(page, "Delete category").getByRole("alert")).toContainText(/product|referenced/i);
  await button(page, "Cancel").click();
  await create(page, "categories", { name: "Spare category" });
  await page.getByLabel("Search rows").fill("Spare");
  await action(page, "Spare category", "Delete category");
  await dialog(page, "Delete category").getByRole("button", { name: "Delete category" }).click();
  await expect(page.getByText("No matching rows")).toBeVisible();
  await page.getByLabel("Search rows").clear();
  await expect(row(page, "Industrial hardware")).toBeVisible();
  await capture(page, "categories-light");
  expect(errors).toEqual([]);
});

test("server queries and row selection stay reactive across updates", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const hardware = await create(page, "categories", { name: "Hardware" });
  const packaging = await create(page, "categories", { name: "Packaging" });
  for (let index = 0; index < 11; index++) {
    const sku = "R-" + String(index).padStart(2, "0");
    await create(page, "products", { name: "Rotor " + sku, sku, base_unit: "each", category_id: hardware.id });
  }
  await create(page, "products", { name: "Shipping carton", sku: "BOX-A", base_unit: "each", category_id: packaging.id });
  await page.goto(inventoryPath);
  await expect(page.getByText("1–10 of 12 rows")).toBeVisible();
  await button(page, "SKU").click();
  await expect(page.getByRole("columnheader", { name: "SKU" })).toHaveAttribute("aria-sort", "ascending");
  await expect(page.getByRole("row").nth(1)).toContainText("BOX-A");
  await page.getByRole("checkbox", { name: "Select Shipping carton" }).check();
  await button(page, "Next").click();
  await expect(page.getByText("11–12 of 12 rows")).toBeVisible();
  await expect(page.getByText("1 selected")).toBeVisible();
  await page.getByLabel("Rows per page").selectOption("25");
  await expect(page.getByText("1–12 of 12 rows")).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Select Shipping carton" })).toBeChecked();
  await page.getByLabel("Filter by category").selectOption({ label: "Hardware" });
  await expect(page.getByText("1–11 of 11 rows")).toBeVisible();
  await page.getByLabel("Search rows").fill("R-02");
  await expect(row(page, "R-02")).toBeVisible();
  await expect(page.getByText("1–1 of 1 rows")).toBeVisible();
  await page.getByLabel("Search rows").fill("Rotor");
  await expect(page.getByText("1–11 of 11 rows")).toBeVisible();
  await expect(row(page, "BOX-A")).toHaveCount(0);
  await page.getByLabel("Rows per page").selectOption("10");
  await page.getByLabel("Filter by status").selectOption("active");
  await button(page, "Next").click();
  await expect(page.getByText("11–11 of 11 rows")).toBeVisible();
  await action(page, "Rotor R-10", "Archive product");
  const archiveRotor = dialog(page, "Archive product");
  await archiveRotor.getByRole("checkbox", { name: /unknown inventory balance/i }).check();
  await button(page, "Archive").click();
  await expect(page.getByText("1–10 of 10 rows")).toBeVisible();
  await expect(button(page, "Previous")).toBeDisabled();

  const isList = (url: URL) => url.pathname === catalogPath + "products";
  const slowSearch = (url: URL) => isList(url) && url.searchParams.get("q") === "R-02";
  let releaseSlow!: () => void;
  const hold = new Promise<void>((resolve) => { releaseSlow = resolve; });
  let slowDelivered!: () => void;
  const delivered = new Promise<void>((resolve) => { slowDelivered = resolve; });
  let slowFinished!: () => void;
  const finished = new Promise<void>((resolve) => { slowFinished = resolve; });
  await page.route(slowSearch, async (route) => {
    const response = await route.fetch();
    slowDelivered();
    await hold;
    await route.fulfill({ response }).catch(() => {});
    slowFinished();
  });
  try {
    await page.getByLabel("Search rows").fill("R-02");
    await delivered;
    await page.getByLabel("Search rows").fill("R-08");
    await expect(row(page, "R-08")).toBeVisible();
  } finally {
    releaseSlow();
    await page.unroute(slowSearch);
  }
  await finished;
  await expect(row(page, "R-02")).toHaveCount(0);

  await page.route(isList, (route) => route.abort("connectionfailed"));
  await page.getByLabel("Search rows").fill("R-07");
  await expect(page.getByText("Unable to load rows")).toBeVisible();
  await page.unroute(isList);
  await button(page, "Retry").click();
  await expect(row(page, "R-07")).toBeVisible();
});

test("protects catalog requests and isolates users and expired sessions", async ({ page, accountFor }) => {
  const redirect = await page.request.get(inventoryPath, { maxRedirects: 0 });
  expect(redirect.status()).toBe(303);
  expect(redirect.headers()["cache-control"]).toContain("private, no-store");
  await page.goto(inventoryPath);
  await expect(page).toHaveURL(/\/login/);
  expect((await page.request.get(catalogPath + "products")).status()).toBe(401);
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Isolated stock" });
  const product = await create(page, "products", { name: "Owner only", sku: "ISOLATED", base_unit: "each", category_id: category.id });
  const own = await page.request.get(catalogPath + "products/" + product.id);
  expect(own.status()).toBe(200);
  expect(own.headers()["cache-control"]).toContain("private, no-store");
  expect((await page.request.post(catalogPath + "categories", { data: { name: "Missing origin" } })).status()).toBe(403);
  expect((await page.request.post(catalogPath + "categories", { headers: { Origin: "https://other.example" }, data: { name: "Foreign write" } })).status()).toBe(403);
  expect((await page.request.post(catalogPath + "categories", { headers: { Origin: siteOrigin }, data: { name: "x".repeat(33_000) } })).status()).toBe(413);
  expect((await page.request.post(catalogPath + "categories", { headers: { Origin: siteOrigin, "Content-Type": "text/plain" }, data: "{}" })).status()).toBe(415);
  expect((await page.request.post(catalogPath + "categories", { headers: { Origin: siteOrigin, "Content-Type": "application/json" }, data: "{" })).status()).toBe(422);
  expect((await page.request.post(catalogPath + "dashboard/overview", { headers: { Origin: siteOrigin } })).status()).toBe(404);
  expect((await page.request.get(catalogPath + "health")).status()).toBe(404);
  await page.context().clearCookies();
  const other = await accountFor();
  await login(page, other);
  expect((await page.request.get(catalogPath + "products/" + product.id)).status()).toBe(404);
  expect((await page.request.patch(catalogPath + "products/" + product.id, { headers: { Origin: siteOrigin }, data: { name: "Other owner" } })).status()).toBe(404);
  await page.goto(inventoryPath);
  await expect(page.getByText("No products yet")).toBeVisible();
  const cookies = await page.context().cookies(siteOrigin);
  const auth = cookies.find(({ name }) => /^sb-127-auth-token$/.test(name));
  if (!auth) throw new Error("Expected the test session to fit in one Supabase cookie.");
  const value = "base64-" + Buffer.from(JSON.stringify(other.expireSession())).toString("base64url");
  await page.context().addCookies([{ ...auth, value }]);
  await page.getByLabel("Search rows").fill("expired session");
  await expect(page).toHaveURL(/\/login\?error=auth/);
});

test("recorded zero is out of stock and catalog fits 320px in both themes", async ({ page, accountFor }) => {
  const subject = process.env.INVENTORY_E2E_ZERO_SUBJECT;
  if (!subject) throw new Error("Set INVENTORY_E2E_ZERO_SUBJECT to the isolated balance fixture owner.");
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await login(page, await accountFor(subject));
  await button(page, "Open command palette").press("Enter");
  const query = dialog(page, "Command palette").getByRole("combobox");
  await query.fill("Inventory");
  await query.press("Enter");
  await expect(page).toHaveURL(inventoryPath);
  await expect(row(page, "ZERO-STOCK-01")).toContainText("Out of stock");
  await expect(row(page, "ZERO-STOCK-01").getByRole("cell", { name: "0", exact: true })).toBeVisible();
  await action(page, "Recorded zero", "Edit product");
  await expect(dialog(page, "Edit product").getByLabel("Base unit")).not.toBeEditable();
  await page.keyboard.press("Escape");
  await setTheme(page, "System", "dark");
  await capture(page, "products-dark");
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto("/dashboard");
  await button(page, "Open navigation").click();
  await page.getByRole("dialog").getByRole("link", { name: "Inventory", exact: true }).click();
  await expect(page).toHaveURL(inventoryPath);
  await expect(row(page, "ZERO-STOCK-01")).toBeVisible();
  await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBe(320);
  const region = page.getByRole("region", { name: "Products scroll area" });
  await region.focus();
  await region.press("ArrowRight");
  await expect.poll(() => region.evaluate((node) => node.scrollLeft)).toBeGreaterThan(0);
  await region.press("ArrowLeft");
  await expect.poll(() => region.evaluate((node) => node.scrollLeft)).toBe(0);
  await capture(page, "mobile-dark");
  await setTheme(page, "Light");
  await capture(page, "mobile-light");
  await button(page, "Add product").click();
  await expect(dialog(page, "Add product")).toBeVisible();
  await expect.poll(() => page.locator("html").evaluate((root) => root.scrollWidth)).toBe(320);
  await capture(page, "mobile-add-light");
  await page.keyboard.press("Escape");
  await expect(button(page, "Add product")).toBeFocused();
});


test("Google OAuth preserves the same subject workspace and isolates a different subject", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const workspace = await page.request.get(catalogPath + "workspace");
  expect(workspace.status()).toBe(200);
  const original = await workspace.json();
  const category = await create(page, "categories", { name: "OAuth workspace" });
  const product = await create(page, "products", { name: "OAuth owner", sku: "OAUTH-OWNER", base_unit: "each", category_id: category.id });
  await button(page, "Account menu").click();
  await button(page, "Sign out").click();
  await expect(page).toHaveURL("/login");
  await button(page, "Continue with Google").click();
  await expect(page).toHaveURL("/dashboard");
  expect(await (await page.request.get(catalogPath + "workspace")).json()).toEqual(original);
  expect((await page.request.get(catalogPath + "products/" + product.id)).status()).toBe(200);

  await button(page, "Account menu").click();
  await button(page, "Sign out").click();
  await expect(page).toHaveURL("/login");
  await accountFor(); // Same fixture email, independently issued subject.
  await button(page, "Continue with Google").click();
  await expect(page).toHaveURL("/dashboard");
  const other = await page.request.get(catalogPath + "workspace");
  expect(other.status()).toBe(200);
  expect((await other.json()).id).not.toBe(original.id);
  expect((await page.request.get(catalogPath + "products/" + product.id)).status()).toBe(404);
});

test("token-hash password recovery retains an existing ES256 workspace and catalog", async ({ page, accountFor }) => {
  const account = await accountFor();
  await login(page, account);
  const workspace = await page.request.get(catalogPath + "workspace");
  expect(workspace.status()).toBe(200);
  const original = await workspace.json();
  const category = await create(page, "categories", { name: "Recovery workspace" });
  const product = await create(page, "products", { name: "Recovery owner", sku: "RECOVERY-OWNER", base_unit: "each", category_id: category.id });
  await button(page, "Account menu").click();
  await button(page, "Sign out").click();
  await expect(page).toHaveURL("/login");
  await page.goto("/forgot-password");
  await page.getByLabel("Email").fill(account.email);
  await button(page, "Send reset link").click();
  await expect(page.getByRole("status").filter({ hasText: /email/i })).toBeVisible();
  await page.context().clearCookies();
  await page.goto(account.callback);
  await expect(page).toHaveURL("/reset-password");
  const newPassword = "Recovered!" + account.password;
  await page.locator('input[name="password"]').fill(newPassword);
  await page.getByLabel("Confirm password").fill(newPassword);
  await button(page, "Update password").click();
  await expect(page).toHaveURL("/dashboard");
  expect(account.password).toBe(newPassword);
  expect(await (await page.request.get(catalogPath + "workspace")).json()).toEqual(original);
  expect((await page.request.get(catalogPath + "products/" + product.id)).status()).toBe(200);
});

test("Settings shows only the current subject's workspace across account switches", async ({ page, accountFor }) => {
  const main = page.getByRole("main");
  const open = async () => {
    await login(page, await accountFor());
    const workspace = await page.request.get(catalogPath + "workspace");
    expect(workspace.status()).toBe(200);
    const { id } = await workspace.json();
    await page.getByRole("link", { name: "Settings", exact: true }).press("Enter");
    await expect(page).toHaveURL("/dashboard/settings");
    await expect(main.locator("code")).toHaveText(id);
    return id;
  };
  const original = await open();
  await main.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL("/login");
  expect(await open()).not.toBe(original);
  await expect(main).not.toContainText(original);
  await page.setViewportSize({ width: 320, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
});

test("permanent product deletion checks exact SKU, unknown stock acknowledgement, cancellation, retry and last-page selection", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Parts" });
  for (let i = 0; i < 10; i++) {
    await create(page, "products", { category_id: category.id, name: "Bolt " + i, sku: "B-" + i, base_unit: "each" });
  }
  const product = await create(page, "products", { category_id: category.id, name: "Washer", sku: "Wa-01", base_unit: "each" });
  const path = catalogPath + "products/" + product.id;
  expect((await page.request.delete(path, { headers: { Origin: "https://other.example" }, data: { sku: "Wa-01" } })).status()).toBe(403);
  await page.goto(inventoryPath);
  await setTheme(page, "Dark");
  await button(page, "Next").click();
  await page.getByRole("checkbox", { name: "Select Washer" }).check();
  const trigger = button(page, "Actions for Washer");
  await trigger.press("Enter");
  const remove = page.getByRole("menuitem", { name: "Delete product" });
  await expect(page.getByRole("separator")).toBeVisible();
  await page.keyboard.press("End");
  await expect(remove).toBeFocused();
  await remove.press("Enter");
  const modal = dialog(page, "Delete product permanently?");
  await expect(modal).toContainText("Washer");
  await expect(modal).toContainText("Wa-01");
  const confirm = button(page, "Delete product");
  const input = modal.getByLabel("Confirm SKU");
  const ack = modal.getByRole("checkbox", { name: /unknown inventory balance/i });
  await expect(ack).not.toBeChecked();
  await expect(button(page, "Cancel")).toBeFocused();
  for (const sku of ["", "wa-01", "Wa-01 ", "Wa-0"]) {
    await input.fill(sku);
    await expect(confirm).toBeDisabled();
  }
  await input.fill("Wa-01");
  await expect(confirm).toBeDisabled();
  await ack.check();
  await expect(confirm).toBeEnabled();
  await button(page, "Cancel").press("Enter");
  await expect(trigger).toBeFocused();
  await action(page, "Washer", "Delete product");
  await expect(input).toHaveValue("");
  await expect(ack).not.toBeChecked();
  await input.fill("Wa-01");
  await ack.check();
  await page.route(path, route => route.abort(), { times: 1 });
  await confirm.click();
  await expect(modal.getByRole("alert")).toContainText("Try again");
  expect((await page.request.get(path)).status()).toBe(200);
  let release!: () => void;
  const wait = new Promise<void>(resolve => { release = resolve; });
  await page.route(path, async route => { await wait; await route.continue(); }, { times: 1 });
  await confirm.click();
  try {
    await expect(confirm).toHaveAttribute("aria-busy", "true");
    await expect(confirm).toBeDisabled();
    await page.keyboard.press("Escape");
    await expect(modal).toBeVisible();
  } finally { release(); }
  await expect(page.getByText("Product permanently deleted", { exact: true }).first()).toBeVisible();
  await expect(modal).toHaveCount(0);
  await expect(page.getByText("1–10 of 10 rows")).toBeVisible();
  await expect(page.getByText("1 selected")).toHaveCount(0);
  await expect(row(page, "Wa-01")).toHaveCount(0);
  expect((await page.request.get(path)).status()).toBe(404);
});

test("product with purchase history blocks deletion and guides user to reconcile or archive at 320px", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Parts" });
  const product = await create(page, "products", { category_id: category.id, name: "Nut", sku: "N-01", base_unit: "each" });
  const path = catalogPath + "products/" + product.id;
  expect((await page.request.post(path + "/opening-stock", { headers: { Origin: siteOrigin },
    data: { quantity: 0, reason: "Counted fixture stock", idempotency_key: crypto.randomUUID() } })).status()).toBe(201);
  const vendor = await create(page, "suppliers", { name: "Test supplier" });
  const order = await page.request.post(catalogPath + "purchase-orders", { headers: { Origin: siteOrigin }, data: {
    supplier_id: vendor.id, reference: "TEST-01", currency: "USD", order_date: "2025-01-01",
    items: [{ product_id: product.id, ordered_quantity: 2, unit_cost: "0.1000" }],
  } });
  expect(order.status()).toBe(201);
  await page.goto(inventoryPath);
  await setTheme(page, "Light");
  await page.setViewportSize({ width: 320, height: 720 });
  await action(page, "Nut", "Delete product");
  const modal = dialog(page, "Delete product permanently?");
  expect(await modal.evaluate(el => el.scrollWidth <= el.clientWidth && document.documentElement.scrollWidth <= 320)).toBe(true);
  await modal.getByLabel("Confirm SKU").fill("N-01");
  await button(page, "Delete product").press("Enter");
  await expect(modal.getByRole("alert")).toContainText("pending purchase orders");
  await expect(button(page, "Archive product")).toHaveCount(0);
  expect((await page.request.get(path)).status()).toBe(200);
  expect(await (await page.request.get(catalogPath + "purchase-orders")).json()).toMatchObject({ total: 1 });
});
