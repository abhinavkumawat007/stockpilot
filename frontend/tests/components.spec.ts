import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/dev/components");
  await expect(page.getByRole("heading", { name: "Component library" })).toBeVisible();
  await expect(page.getByRole("radio", { name: "Dark" })).toBeChecked();
});

test("busy and disabled buttons are inert and expose distinct states", async ({ page }) => {
  const busy = page.getByRole("button", { name: "Saving…" });
  const disabled = page.getByRole("button", { name: "Disabled" });
  for (const button of [busy, disabled]) {
    await expect(button).toBeDisabled();
    await button.evaluate((element) => element.focus());
    await expect(button).not.toBeFocused();
  }
  await expect(busy).toHaveAttribute("aria-busy", "true");
  await expect(disabled).not.toHaveAttribute("aria-busy", "true");
  await expect(page.getByRole("progressbar", { name: "Determinate", exact: true })).toHaveAttribute("value", "64");
  await expect(page.getByRole("progressbar", { name: "Indeterminate" })).not.toHaveAttribute("value");
});

for (const [trigger, title, close, last] of [
  ["Discard draft", "Discard draft?", "Close dialog", "Discard"],
  ["Open sheet", "Display options", "Close sheet", "Done"],
]) {
  test(`${title} traps keyboard focus, closes on Escape and returns focus`, async ({ page }) => {
    const opener = page.getByRole("button", { name: trigger });
    await opener.press("Enter");
    const dialog = page.getByRole("dialog", { name: title });
    const first = dialog.getByRole("button", { name: close });
    await expect(first).toBeFocused();
    await page.keyboard.press("Shift+Tab");
    await expect(dialog.getByRole("button", { name: last, exact: true })).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(first).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(opener).toBeFocused();
  });
}

test("field validation associates both hint and error and recovers on edit", async ({ page }) => {
  const field = page.getByRole("textbox", { name: "View name" });
  await expect(page.getByRole("textbox", { name: "Workspace" })).toBeDisabled();
  await field.fill("ab");
  await expect(field).toHaveAttribute("aria-invalid", "true");
  await expect(field).toHaveAccessibleDescription("Enter at least three characters. View name is too short.");
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("View name is too short.");
  await field.fill("Receiving");
  await expect(field).not.toHaveAttribute("aria-invalid", "true");
  await expect(field).toHaveAccessibleDescription("Enter at least three characters.");
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

test("selection controls, tooltip and chart table work from the keyboard", async ({ page }) => {
  const select = page.getByRole("combobox", { name: "Period" });
  await select.press("m");
  await expect(select).toHaveValue("Month");
  const checkbox = page.getByRole("checkbox", { name: "Include labels" });
  const toggle = page.getByRole("switch", { name: "Compact view" });
  await checkbox.press("Space");
  await expect(checkbox).not.toBeChecked();
  await toggle.press("Space");
  await expect(toggle).toBeChecked();

  const showTable = page.getByRole("button", { name: "Show data table" });
  await showTable.focus();
  await expect(page.getByRole("tooltip")).toHaveText("Show data table");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("tooltip")).toBeHidden();
  await showTable.press("Enter");
  await expect(page.getByRole("table").getByRole("row")).toHaveCount(5);
});

test("tabs switch metric and chart states with keyboard navigation and retry", async ({ page }) => {
  const chart = page.getByRole("article", { name: "Receiving volume" });
  const metric = page.getByRole("article", { name: "Units received" });
  await expect(metric).toContainText("+8.4%");
  await expect(page.getByText("Inventory counts needed")).toBeVisible();
  await page.getByRole("tab", { name: "Preview" }).press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Loading" })).toHaveAttribute("aria-selected", "true");
  await expect(metric).toHaveAttribute("aria-busy", "true");
  await expect(metric.getByRole("status")).toHaveText("Loading Units received");
  await expect(chart.getByRole("status")).toHaveText("Loading Receiving volume");
  await page.keyboard.press("ArrowRight");
  await expect(chart.getByRole("heading", { name: "No data available" })).toBeVisible();
  await expect(metric).not.toContainText("%");
  await page.keyboard.press("ArrowRight");
  await expect(chart.getByRole("alert")).toContainText("Unable to load chart");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("tab", { name: "Preview" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Preview" })).toBeFocused();
  await expect(chart.getByRole("list")).toBeVisible();
});

test("feedback changes tone and toast notifications can be dismissed", async ({ page }) => {
  await page.getByRole("button", { name: "Danger" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("could not be loaded");
  await page.getByRole("button", { name: "Show toast" }).click();
  const dismiss = page.getByRole("button", { name: "Dismiss notification" });
  await expect(dismiss).toBeVisible();
  await dismiss.press("Enter");
  await expect(dismiss).toBeHidden();
});

test("controls follow dark, light and system with reduced motion at phone and desktop widths", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" || /hydrat/i.test(message.text())) errors.push(message.text());
  });
  await page.reload();
  await expect(page.getByRole("radio", { name: "Dark" })).toBeChecked();
  const input = page.getByRole("textbox", { name: "View name" });
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await page.evaluate(() => document.fonts.ready);
  await expect(page.getByRole("button", { name: "Saving…" }).locator("svg")).toHaveCSS("animation-name", "none");
  for (const [theme, background] of [
    ["Dark", "rgb(16, 16, 16)"], ["Light", "rgb(246, 245, 243)"], ["System", "rgb(246, 245, 243)"],
  ]) {
    await page.getByRole("radio", { name: theme }).press("Space");
    await expect(input).toHaveCSS("background-color", background);
    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({ width, height: 840 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    }
  }
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(input).toHaveCSS("background-color", "rgb(16, 16, 16)");
  expect(errors).toEqual([]);
});
