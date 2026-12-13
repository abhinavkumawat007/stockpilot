import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/dev/components");
  await expect(page.getByRole("region", { name: "Data Table Lab" })).toBeVisible();
});

test("search and exact column filters combine, and sort announces its direction", async ({ page }) => {
  const table = page.getByRole("table", { name: "Sample inventory" });
  const lab = page.getByRole("region", { name: "Data Table Lab" });
  const sort = table.getByRole("button", { name: "Product", exact: true });
  await sort.press("Enter");
  await expect(table.getByRole("columnheader", { name: "Product" })).toHaveAttribute("aria-sort", "ascending");
  await expect(table.getByRole("row").nth(1)).toContainText("Bubble wrap");
  await sort.press("Enter");
  await expect(table.getByRole("columnheader", { name: "Product" })).toHaveAttribute("aria-sort", "descending");
  await expect(table.getByRole("row").nth(1)).toContainText("Storage crate");

  await lab.getByRole("searchbox", { name: "Search rows" }).fill("sp-10");
  await lab.getByRole("combobox", { name: "Category", exact: true }).selectOption("Packaging");
  await lab.getByLabel("Stock status").selectOption("In stock");
  await expect(table.getByRole("row")).toHaveCount(2);
  await expect(table.getByRole("row").nth(1)).toContainText("Packing tape");

  await lab.getByRole("searchbox").fill("no matching product");
  await expect(lab.getByRole("heading", { name: "No matching rows" })).toBeVisible();
  await lab.getByRole("button", { name: "Clear filters" }).click();
  await expect(table.getByRole("row")).toHaveCount(6);
  await expect(lab.getByLabel("Stock status")).toHaveValue("");
});

test("page size and selection preserve stable IDs across pages and sorting", async ({ page }) => {
  const lab = page.getByRole("region", { name: "Data Table Lab" });
  const next = lab.getByRole("button", { name: "Next", exact: true });
  const previous = lab.getByRole("button", { name: "Previous", exact: true });
  const all = lab.getByRole("checkbox", { name: "Select all rows on this page" });
  const tape = lab.getByRole("checkbox", { name: "Select Packing tape" });
  await expect(previous).toBeDisabled();
  await tape.press("Space");
  await expect(tape).toBeChecked();
  await expect(all).toHaveJSProperty("indeterminate", true);
  await next.click();
  await expect(tape).toHaveCount(0);
  await expect(lab.getByText("6–10 of 12 rows")).toBeVisible();
  await all.check();
  await expect(lab.getByText("6 selected")).toBeVisible();
  await previous.click();
  await expect(tape).toBeChecked();
  await lab.getByLabel("Rows per page").selectOption("25");
  await expect(lab.getByText("1–12 of 12 rows")).toBeVisible();
  await expect(next).toBeDisabled();
  await lab.getByRole("button", { name: "On hand", exact: true }).press("Enter");
  await expect(tape).toBeChecked();
  await lab.getByRole("button", { name: "Clear selection" }).click();
  await expect(tape).not.toBeChecked();
  await expect(all).toHaveJSProperty("indeterminate", false);
});

test("column visibility and scrolling work at 320px in both themes", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" });
  const lab = page.getByRole("region", { name: "Data Table Lab" });
  const table = lab.getByRole("table");
  const scroller = lab.getByRole("region", { name: "Sample inventory scroll area" });
  await expect(scroller).toBeVisible();
  expect(await scroller.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(true);
  await scroller.focus();
  await page.keyboard.press("ArrowRight");
  await expect.poll(() => scroller.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);

  await lab.locator("summary").filter({ hasText: "Columns" }).press("Enter");
  const warehouse = lab.getByRole("checkbox", { name: "Warehouse" });
  await warehouse.press("Space");
  await expect(table.getByRole("columnheader", { name: "Warehouse" })).toHaveCount(0);
  await warehouse.press("Space");
  await expect(table.getByRole("columnheader", { name: "Warehouse" })).toBeVisible();

  const dark = await table.locator("thead").evaluate((element) => getComputedStyle(element).backgroundColor);
  await page.getByRole("radio", { name: "Light", exact: true }).press("Space");
  await expect(table.locator("thead")).not.toHaveCSS("background-color", dark);
  await page.getByRole("radio", { name: "System", exact: true }).press("Space");
  await expect(table.locator("thead")).toHaveCSS("background-color", dark);
  expect(await page.locator("html").evaluate((element) => element.scrollWidth)).toBe(320);
});

test("table lab previews loading, empty and recoverable error states", async ({ page }) => {
  const lab = page.getByRole("region", { name: "Data Table Lab" });
  const preview = lab.getByLabel("Table preview");
  await preview.selectOption("loading");
  await expect(lab.getByRole("status", { name: "" }).filter({ hasText: "Loading rows" })).toBeAttached();
  await expect(lab.getByRole("table")).toHaveCount(0);
  await preview.selectOption("empty");
  await expect(lab.getByRole("heading", { name: "No rows available" })).toBeVisible();
  await preview.selectOption("error");
  await expect(lab.getByRole("alert")).toContainText("The sample inventory could not be loaded.");
  await lab.getByRole("button", { name: "Retry" }).press("Enter");
  await expect(lab.getByRole("table")).toBeVisible();
});
