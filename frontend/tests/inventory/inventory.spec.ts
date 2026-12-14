import { expect, test as base, type Page } from "@playwright/test";
import type { JsonWebKey } from "node:crypto";
import { once } from "node:events";
import { mkdir, readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { authOrigin, createProvider, siteOrigin } from "../auth/provider";

type Account = ReturnType<typeof createProvider>["state"];
const inventoryPath = "/dashboard/inventory";
const catalogPath = "/api/inventory/";
const test = base.extend<{ accountFor: (subject?: string) => Promise<Account> }>({
  accountFor: async ({ page }, provide) => {
    const keyFile = process.env.INVENTORY_E2E_KEY_FILE;
    if (!keyFile) throw new Error("Set INVENTORY_E2E_KEY_FILE to the disposable fixture key.");
    const signingJwk = JSON.parse(await readFile(keyFile, "utf8")) as JsonWebKey;
    let server: ReturnType<typeof createProvider>["server"] | undefined;
    async function stop() {
      if (!server) return;
      const closed = once(server, "close");
      server.close();
      server.closeAllConnections();
      await closed;
    }
    await page.route("**/*", (route) => new URL(route.request().url()).origin === siteOrigin ? route.continue() : route.abort());
    try {
      await provide(async (subject) => {
        await stop();
        const fixture = createProvider({ subject, signingJwk });
        server = fixture.server;
        const origin = new URL(authOrigin);
        server.listen(Number(origin.port), origin.hostname);
        await once(server, "listening");
        return fixture.state;
      });
    } finally {
      await stop();
    }
  },
});

async function login(page: Page, account: Account) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(account.email);
  await page.locator('input[name="password"]').fill(account.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("/dashboard");
}

const dialog = (page: Page, name: string) => page.getByRole("dialog", { name, exact: true });
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const row = (page: Page, value: string) => page.getByRole("row").filter({ has: page.getByText(value, { exact: true }) });

async function action(page: Page, name: string, label: string, keyboard = false) {
  const trigger = button(page, "Actions for " + name);
  if (keyboard) await trigger.press("Enter");
  else {
    await trigger.click();
    await expect(trigger).toHaveAttribute("aria-expanded", "true");
  }
  const item = page.getByRole("menuitem", { name: label });
  if (keyboard) {
    await expect(item).toBeFocused();
    await item.press("Enter");
  } else await item.click();
  return trigger;
}

async function capture(page: Page, name: string) {
  const directory = process.env.INVENTORY_E2E_CAPTURE_DIR;
  if (!directory) return;
  await mkdir(directory, { recursive: true });
  await page.screenshot({ path: resolve(directory, name + ".png"), animations: "disabled", fullPage: true });
}

async function setTheme(page: Page, name: "Dark" | "Light" | "System", expected = name.toLowerCase()) {
  await page.getByRole("radio", { name, exact: true }).press("Space");
  await expect(page.locator("html")).toHaveClass(new RegExp(expected));
}

async function create(page: Page, resource: "products" | "categories", data: object) {
  const response = await page.request.post(catalogPath + resource, { headers: { Origin: siteOrigin }, data });
  expect(response.status()).toBe(201);
  return await response.json() as { id: string };
}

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
  await page.goto(inventoryPath);
  await expect(page).toHaveURL(/\/login/);
  expect((await page.request.get(catalogPath + "products")).status()).toBe(401);
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Isolated stock" });
  const product = await create(page, "products", { name: "Owner only", sku: "ISOLATED", base_unit: "each", category_id: category.id });
  const own = await page.request.get(catalogPath + "products/" + product.id);
  expect(own.status()).toBe(200);
  expect(own.headers()["cache-control"]).toContain("private, no-store");
  expect((await page.request.post(catalogPath + "categories", { headers: { Origin: "https://other.example" }, data: { name: "Foreign write" } })).status()).toBe(403);
  expect((await page.request.post(catalogPath + "categories", { headers: { Origin: siteOrigin }, data: { name: "x".repeat(33_000) } })).status()).toBe(413);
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
