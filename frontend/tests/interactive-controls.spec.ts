import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/dev/components");
  await expect(page.getByRole("region", { name: "Interactive Controls Lab" })).toBeVisible();
});

test("command palette finds destinations, skips planned entries and restores focus", async ({ page }) => {
  const trigger = page.getByRole("button", { name: "Open command palette" });
  await trigger.focus();
  await page.keyboard.press("Control+k");
  const palette = page.getByRole("dialog", { name: "Command palette" });
  const search = palette.getByRole("combobox");
  await expect(search).toBeFocused();
  await search.press("ArrowDown");
  await expect(palette.getByRole("option", { name: "Overview" })).toHaveAttribute("aria-selected", "true");
  await search.press("ArrowDown");
  await expect(palette.getByRole("option", { name: "StockPilot home" })).toHaveAttribute("aria-selected", "true");
  await search.fill("inventory");
  await expect(palette.getByRole("option", { name: "Inventory Planned" })).toHaveAttribute("aria-disabled", "true");
  await search.press("Enter");
  await expect(palette).toBeVisible();
  await search.press("Escape");
  await expect(trigger).toBeFocused();
  await page.keyboard.press("Meta+k");
  await search.fill("public landing");
  await search.press("Enter");
  await expect(page).toHaveURL("/");
});

test("date presets are inclusive and a reversed custom range is rejected", async ({ page }) => {
  const lab = page.getByRole("region", { name: "Interactive Controls Lab" });
  const start = lab.getByLabel("Start date");
  const end = lab.getByLabel("End date");
  for (const [days, date] of [["7", "2026-12-07"], ["14", "2026-11-30"], ["30", "2026-11-14"], ["90", "2026-09-15"]]) {
    await lab.getByRole("button", { name: days + " days", exact: true }).click();
    await expect(start).toHaveValue(date);
    await expect(end).toHaveValue("2026-12-13");
  }
  await start.fill("2026-12-14");
  await expect(lab.getByRole("alert")).toContainText("End date must be on or after the start date.");
  await expect(end).toHaveAttribute("aria-invalid", "true");
  await expect(start).toHaveAccessibleDescription("End date must be on or after the start date.");
  await end.fill("2026-12-14");
  await expect(lab.getByRole("alert")).toHaveCount(0);
  await expect(lab.getByRole("status")).toContainText("2026-12-14 through 2026-12-14");
});

test("keyboard file chooser and drag-and-drop validate local files", async ({ page }) => {
  const lab = page.getByRole("region", { name: "Interactive Controls Lab" });
  const chooser = page.waitForEvent("filechooser");
  await lab.getByRole("button", { name: "Choose file" }).press("Enter");
  await (await chooser).setFiles({ name: "wrong.txt", mimeType: "text/plain", buffer: Buffer.from("sample") });
  await expect(lab.getByRole("alert")).toContainText("Choose an accepted file type.");

  const input = lab.locator("input[type=file]");
  await input.setInputFiles({ name: "large.csv", mimeType: "text/csv", buffer: Buffer.alloc(1025) });
  await expect(lab.getByRole("alert")).toContainText("The file exceeds the size limit.");

  await lab.locator(".file-drop").evaluate((element) => {
    const dataTransfer = new DataTransfer();
    dataTransfer.items.add(new File(["sku,units\nA,3"], "sample.csv", { type: "text/csv" }));
    element.dispatchEvent(new DragEvent("drop", { dataTransfer, bubbles: true, cancelable: true }));
  });
  await expect(lab.getByRole("status")).toContainText("sample.csv");
  await expect(lab.getByRole("status")).toContainText("13 bytes");
  await expect(lab.getByRole("alert")).toHaveCount(0);
  await lab.getByRole("button", { name: "Remove file" }).press("Enter");
  await expect(lab.getByText("sample.csv")).toHaveCount(0);
  await expect(lab.getByRole("button", { name: "Choose file" })).toBeFocused();
});

test("dropdown keyboard navigation skips disabled items and restores focus", async ({ page }) => {
  const trigger = page.getByRole("button", { name: "Sample actions" });
  await trigger.press("ArrowDown");
  const menu = page.getByRole("menu");
  await expect(menu.getByRole("menuitem", { name: "Duplicate sample" })).toBeFocused();
  await expect(page.getByRole("main")).toBeVisible();
  await expect(menu.getByRole("menuitem", { name: "Export sample" })).toHaveAttribute("aria-disabled", "true");
  await page.keyboard.press("ArrowDown");
  const discard = menu.getByRole("menuitem", { name: "Discard sample" });
  await expect(discard).toBeFocused();
  await discard.press("Enter");
  await expect(menu).toBeHidden();
  await expect(trigger).toBeFocused();
  await expect(page.getByText("Sample discard selected.")).toBeVisible();
  await trigger.press("ArrowDown");
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();
});

test("slider keyboard steps and confirmation wait for one action", async ({ page }) => {
  const slider = page.getByRole("slider", { name: "Demand adjustment" });
  await slider.press("ArrowRight");
  await expect(slider).toHaveValue("5");
  await expect(slider).toHaveAttribute("aria-valuetext", "5 %");
  await slider.press("End");
  await expect(slider).toHaveValue("20");
  const trigger = page.getByRole("button", { name: "Reset sample", exact: true });
  await trigger.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Reset sample adjustment?" });
  const cancel = dialog.getByRole("button", { name: "Cancel" });
  await expect(cancel).toBeFocused();
  await cancel.press("Enter");
  await expect(trigger).toBeFocused();
  await expect(slider).toHaveValue("20");

  await trigger.press("Enter");
  const confirm = dialog.getByRole("button", { name: "Reset adjustment" });
  await confirm.press("Enter");
  await expect(confirm).toBeDisabled();
  await expect(confirm).toHaveAttribute("aria-busy", "true");
  await expect(cancel).toBeDisabled();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeVisible();
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
  await expect(slider).toHaveValue("0");
  await expect(page.getByText("Sample resets completed: 1")).toBeVisible();
});

test("interactive controls and palette fit 320px in both palettes with reduced motion", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" });
  const radio = (name: string) => page.getByRole("radio", { name, exact: true });
  const controls = page.getByRole("region", { name: "Interactive Controls Lab" });
  const card = controls.locator(".panel").first();
  const dark = await card.evaluate((element) => getComputedStyle(element).backgroundColor);
  await radio("Light").press("Space");
  await expect(card).not.toHaveCSS("background-color", dark);
  await radio("System").press("Space");
  await expect(card).toHaveCSS("background-color", dark);
  await expect.poll(() => page.locator("html").evaluate((element) => element.scrollWidth)).toBe(320);
  await page.keyboard.press("Control+k");
  const dialog = page.getByRole("dialog", { name: "Command palette" });
  await expect(dialog).toHaveCSS("animation-name", "none");
  expect((await dialog.boundingBox())?.width).toBeLessThan(320);
});
