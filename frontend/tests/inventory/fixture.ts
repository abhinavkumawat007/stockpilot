import { expect, test as base, type Page } from "@playwright/test";
import type { JsonWebKey } from "node:crypto";
import { once } from "node:events";
import { mkdir, readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { authOrigin, createProvider, siteOrigin } from "../auth/provider";

type Account = ReturnType<typeof createProvider>["state"];
export const inventoryPath = "/dashboard/inventory";
export const catalogPath = "/api/inventory/";
export const test = base.extend<{ accountFor: (subject?: string) => Promise<Account> }>({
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
    const publicProbes = new Set(["http://127.0.0.1:8105/api/v1/health", "http://127.0.0.1:8105/api/v1/ready"]);
    await page.route("**/*", (route) => {
      const url = route.request().url();
      return [siteOrigin, authOrigin].includes(new URL(url).origin) || publicProbes.has(url) ? route.continue() : route.abort();
    });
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

export async function login(page: Page, account: Account) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(account.email);
  await page.locator('input[name="password"]').fill(account.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("/dashboard");
}

export const dialog = (page: Page, name: string) => page.getByRole("dialog", { name, exact: true });
export const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
export const row = (page: Page, value: string) => page.getByRole("row").filter({ has: page.getByText(value, { exact: true }) });

export async function action(page: Page, name: string, label: string, keyboard = false) {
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

export async function capture(page: Page, name: string) {
  const directory = process.env.INVENTORY_E2E_CAPTURE_DIR;
  if (!directory) return;
  await mkdir(directory, { recursive: true });
  await page.screenshot({ path: resolve(directory, name + ".png"), animations: "disabled", fullPage: true });
}

export async function setTheme(page: Page, name: "Dark" | "Light" | "System", expected = name.toLowerCase()) {
  await page.getByRole("radio", { name, exact: true }).press("Space");
  await expect(page.locator("html")).toHaveClass(new RegExp(expected));
}

export async function create(page: Page, resource: "products" | "categories" | "suppliers", data: object) {
  const response = await page.request.post(catalogPath + resource, { headers: { Origin: siteOrigin }, data });
  expect(response.status()).toBe(201);
  return await response.json() as { id: string };
}

