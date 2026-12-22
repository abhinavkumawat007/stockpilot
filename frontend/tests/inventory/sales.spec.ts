import { expect } from "@playwright/test";
import { siteOrigin } from "../auth/provider";
import { isChallengerUnavailable, isForecast, csvColumns } from "../../lib/sales";
import { button, catalogPath, create, dialog, login, setTheme, test } from "./fixture";

const salesPath = "/dashboard/sales";
const day = "2025-01-28";
const csv = (id: string, dates: string[], value = "0") => csvColumns.join(",") + "\n" +
  dates.map((date) => [id, date, "each", value, "customer_sales_report", "Synthetic daily report", "complete", "true"].join(",")).join("\n");
const first27 = Array.from({ length: 27 }, (_, i) => `2025-01-${String(i + 1).padStart(2, "0")}`);

test("sales entry, strict CSV preview and correction update readiness", async ({ page, accountFor }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" });
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Sales fixtures" });
  const product = await create(page, "products", { name: "Daily sales widget", sku: "SALES-001", base_unit: "each", category_id: category.id });
  await page.getByRole("link", { name: "Sales History", exact: true }).click();
  await expect(page).toHaveURL(salesPath);
  await expect(page.getByRole("heading", { name: "No sales observations" })).toBeVisible();
  await page.getByRole("region", { name: "Sales filters" }).getByLabel("Product", { exact: true }).selectOption(product.id);
  await page.getByLabel("Readiness origin (UTC)").fill(day);
  const readiness = page.getByRole("region", { name: "Forecast readiness" });
  const url = catalogPath + "forecasts?product_id=" + product.id + "&forecast_origin=" + day;
  const forecast = async () => {
    const response = await page.request.get(url);
    expect(response.status()).toBe(200);
    expect(response.headers()["cache-control"]).toContain("private, no-store");
    const data: unknown = await response.json();
    if (!isForecast(data)) throw new Error("Invalid forecast contract");
    return data;
  };
  async function unavailable(status: "ready" | "insufficient_data") {
    const response = await page.request.get(url + "&strategy=lightgbm");
    expect(response.status()).toBe(200);
    expect(response.headers()["cache-control"]).toContain("private, no-store");
    const data: unknown = await response.json();
    if (!isChallengerUnavailable(data)) throw new Error("Unexpected challenger response");
    expect(data.readiness.status).toBe(status);
    expect(data.model_version).toBe("m5-trial13-development-v1");
    expect(data.forecast).toBeNull();
    expect(data.strategy_used).toBeNull();
  }
  await unavailable("insufficient_data");
  expect((await page.request.get(url + "&strategy=unsupported")).status()).toBe(422);
  expect((await forecast()).forecast).toBeNull();
  expect((await page.request.get(url + "&workspace_id=invalid")).status()).toBe(422);
  expect((await page.request.get(catalogPath + "forecasts?product_id=invalid")).status()).toBe(422);
  expect((await page.request.get(catalogPath + "forecasts?product_id=" + product.id + "&forecast_origin=no")).status()).toBe(422);
  await expect(readiness).toContainText("0/28");
  await button(page, "Record sales").press("Enter");
  const form = dialog(page, "Record daily sales");
  await expect(form).toBeVisible();
  await form.getByLabel("Product", { exact: true }).selectOption(product.id);
  await form.getByLabel("Business date (UTC)").fill(day);
  await form.getByLabel("Units sold").fill("-1");
  await form.getByRole("checkbox").check();
  await button(page, "Save sales").click();
  await expect(form.getByRole("alert")).toContainText("nonnegative");
  await form.getByLabel("Units sold").fill("0");
  await form.getByLabel("Source reference (optional)").fill("Synthetic daily report");
  await button(page, "Save sales").click();
  await expect(form).toBeHidden();
  await expect(button(page, "Record sales")).toBeFocused();
  await expect(readiness).toContainText("1/28");
  await expect(page.getByRole("row").filter({ hasText: day })).toContainText("0 each");

  await button(page, "Import CSV").click();
  const importer = dialog(page, "Import daily sales");
  const file = importer.locator('input[type="file"]');
  await file.setInputFiles({ name: "invalid.csv", mimeType: "text/csv", buffer: Buffer.from(csv(product.id, [day, day], "-1")) });
  await button(page, "Preview CSV").click();
  await expect(importer.getByText("Duplicate product and business date in this file.")).toHaveCount(2);
  await expect(button(page, "Commit import")).toBeDisabled();
  await file.setInputFiles({ name: "daily.csv", mimeType: "text/csv", buffer: Buffer.from(csv(product.id, first27)) });
  await button(page, "Preview CSV").click();
  await expect(importer.getByRole("heading", { name: "Validation preview" })).toBeVisible();
  await expect(importer.getByRole("region", { name: "CSV validation results" }).getByText("New daily observation.")).toHaveCount(27);
  await expect(button(page, "Commit import")).toBeDisabled();
  await importer.getByRole("checkbox").check();
  await button(page, "Commit import").click();
  await expect(importer).toBeHidden();
  await expect(page.getByText("Imported daily.csv. 27 new observations, 0 identical observations retained.")).toBeVisible();
  await expect(readiness).toContainText("28/28");
  await expect(readiness.getByRole("link", { name: /Open Demand Forecasting/ })).toHaveAttribute("href", "/dashboard/forecasts");
  await unavailable("ready");
  const ready = await forecast();
  expect(ready.forecast?.predictions).toHaveLength(28);
  expect(ready.forecast?.total_predicted_units).toBe("0");
  expect(ready.user_attested_days).toBe(28);
  await expect(readiness.getByText("Ready", { exact: true })).toBeVisible();
  await page.getByRole("row").filter({ hasText: day }).getByRole("button", { name: "View revisions (1)" }).click();
  const history = dialog(page, "Sales revision history");
  await expect(history).toContainText("User-attested");
  await button(page, "Correct current observation").click();
  const correction = dialog(page, "Correct daily sales");
  await correction.getByLabel("Coverage").selectOption("unknown");
  await expect(correction.getByLabel("Units sold")).toBeDisabled();
  await correction.getByLabel("Correction reason").fill("Coverage is uncertain");
  await button(page, "Save correction").click();
  await expect(readiness).toContainText("27/28");
  await expect(readiness).toContainText("Insufficient data");
  await expect(page.getByRole("row").filter({ hasText: day })).toContainText("Unknown");
  await page.getByRole("row").filter({ hasText: day }).getByRole("button", { name: "View revisions (2)" }).click();
  await expect(history.getByText("Revision 1 · 0 each")).toBeVisible();
  await expect(history.getByText("Revision 2 · Current · Unknown")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(history).toBeHidden();
  await page.reload();
  await expect(page.getByRole("row").filter({ hasText: day })).toContainText("Unknown");

  await page.setViewportSize({ width: 320, height: 720 });
  for (const theme of ["Dark", "Light", "System"] as const) {
    await setTheme(page, theme, theme === "System" ? "dark" : theme.toLowerCase());
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  }
  await button(page, "Import CSV").press("Enter");
  await expect(importer).toBeVisible();
  expect(await importer.evaluate((element) => element.scrollWidth <= element.clientWidth + 1)).toBe(true);
  await page.keyboard.press("Escape");
  await expect(button(page, "Import CSV")).toBeFocused();
  expect(errors).toEqual([]);
});

test("sales routes enforce session, same-origin writes, and workspace boundaries", async ({ page, accountFor }) => {
  expect((await page.request.get(salesPath, { maxRedirects: 0 })).status()).toBe(303);
  expect((await page.request.get(catalogPath + "sales")).status()).toBe(401);
  expect((await page.request.get(catalogPath + "forecasts")).status()).toBe(401);
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Private sales" });
  const product = await create(page, "products", { name: "Owner sales", sku: "PRIVATE-SALES", base_unit: "each", category_id: category.id });
  const url = catalogPath + "sales/imports/preview";
  const data = { filename: "private.csv", csv_text: csv(product.id, [day]) };
  expect((await page.request.post(url, { data })).status()).toBe(403);
  const response = await page.request.post(url, { headers: { Origin: siteOrigin }, data });
  expect(response.status()).toBe(200);
  expect(response.headers()["cache-control"]).toContain("private, no-store");
  expect((await page.request.post(url, { headers: { Origin: siteOrigin }, data: { ...data, csv_text: "x".repeat(262145) } })).status()).toBe(413);
  await page.context().clearCookies();
  const other = await accountFor();
  await login(page, other);
  const foreign = await page.request.post(url, { headers: { Origin: siteOrigin }, data });
  expect(foreign.status()).toBe(200);
  const preview = await foreign.json();
  expect(preview.rows[0]).toMatchObject({ status: "invalid", product_name: null, sku: null });
  expect((await page.request.get(catalogPath + "forecasts/readiness?product_id=" + product.id)).status()).toBe(404);
  expect((await page.request.get(catalogPath + "forecasts?strategy=lightgbm&product_id=" + product.id)).status()).toBe(404);
  await page.goto(salesPath);
  await expect(page.getByRole("heading", { name: "No sales observations" })).toBeVisible();
  const auth = (await page.context().cookies(siteOrigin)).find(({ name }) => name === "sb-127-auth-token");
  if (!auth) throw new Error("Expected the local fixture session cookie.");
  await page.context().addCookies([{ ...auth, value: "base64-" + Buffer.from(JSON.stringify(other.expireSession())).toString("base64url") }]);
  expect((await page.request.get(catalogPath + "forecasts?product_id=" + product.id)).status()).toBe(401);
  await page.getByLabel("Search sales products").fill("expired");
  await expect(page).toHaveURL(/\/login\?error=auth/);
});

test("forecast client propagates transport failure without returning predictions", async () => {
  const { sales } = await import("../../components/sales/client");
  const { mock } = await import("node:test");
  const transport = mock.method(globalThis, "fetch", async (path: string, options: RequestInit) => {
    expect(path).toBe("/api/inventory/forecasts?product_id=product&forecast_origin=2025-01-28");
    expect(options.cache).toBe("no-store");
    throw new TypeError("Synthetic connection failure");
  });
  try {
    await expect(sales.forecast("product", day)).rejects.toThrow("Synthetic connection failure");
  } finally {
    transport.mock.restore();
  }
});
