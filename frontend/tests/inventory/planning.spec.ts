import { randomUUID } from "node:crypto";
import { csvColumns } from "../../lib/sales";
import { mock } from "node:test";
import { expect } from "@playwright/test";
import { planning } from "../../components/inventory/planning";
import { siteOrigin } from "../auth/provider";
import { action, catalogPath, create, dialog, inventoryPath, login, setTheme, test } from "./fixture";

test("planning client uses protected owner policy, revision and inbound routes", async ({ page, accountFor }) => {
  await login(page, await accountFor());
  const category = await create(page, "categories", { name: "Parts" });
  const product = await create(page, "products", { name: "Test part", category_id: category.id, sku: "TEST", base_unit: "each" });
  const supplier = await create(page, "suppliers", { name: "Test supplier" });
  const headers = { Origin: siteOrigin };
  const link = catalogPath + "suppliers/" + supplier.id + "/products/" + product.id;
  expect((await page.request.patch(link, { headers, data: { lead_time_days: 4 } })).status()).toBe(200);
  const url = catalogPath + "replenishment/policies?product_id=" + product.id;
  // Forward the typed client's exact request through the signed-in Playwright cookie jar.
  const transport = mock.method(globalThis, "fetch", async (path: string, options: RequestInit) => {
    expect(options.cache).toBe("no-store");
    const response = await page.request.fetch(path, {
      method: options.method ?? "GET", headers: { ...headers, ...Object.fromEntries(new Headers(options.headers)) },
      data: typeof options.body === "string" ? options.body : undefined,
    });
    expect(response.headers()["cache-control"]).toBe("private, no-store");
    return new Response(await response.text(), { status: response.status() });
  });
  try {
    expect((await planning.policy(product.id)).policy).toBeNull();
    const initial = await planning.readiness(product.id);
    const payload = { supplier_id: supplier.id, terms_updated_at: initial.suppliers[0].terms_updated_at,
      base_unit: "each", lead_time_basis: "calendar_days", reservation_mode: "strict", approved: true,
      safety_stock_units: 0, order_multiple: 3, review_days: 7, expected_revision: 0 } as const;
    expect((await page.request.put(url, { data: payload })).status()).toBe(403);
    expect((await page.request.put(url + "&workspace_id=bad", { headers, data: payload })).status()).toBe(422);
    const saved = await planning.approve(product.id, payload);
    expect(saved.policy?.revision).toBe(1);
    expect(await planning.policy(product.id)).toEqual(saved);
    await expect(planning.approve(product.id, payload)).rejects.toMatchObject({ status: 409 });
    expect((await planning.readiness(product.id)).reason_codes).toContain("reservations_untracked");
    expect((await planning.inbound(product.id)).confirmed_units).toBe("0");
    const blocked = await planning.recommendation(product.id);
    expect(blocked.blockers).toContain("reservations_untracked");
    expect(blocked.recommended_quantity).toBeNull();

    expect((await planning.exposure(product.id)).baseline).toBeNull();
    const opened = await page.request.post(catalogPath + "products/" + product.id + "/opening-stock", {
      headers, data: { quantity: 5, reason: "Fixture opening", idempotency_key: randomUUID() },
    });
    expect(opened.status()).toBe(201);
    const now = Date.now();
    const csv_text = [csvColumns.join(","), ...Array.from({ length: 28 }, (_, i) =>
      [product.id, new Date(now - (28 - i) * 86400000).toISOString().slice(0, 10), "each", 2,
        "customer_sales_report", "Synthetic report", "complete", "true"].join(","))].join("\n");
    const data = { filename: "fixture.csv", csv_text };
    const imports = catalogPath + "sales/imports/";
    const preview = await page.request.post(imports + "preview", { headers, data });
    expect(preview.status()).toBe(200);
    const commit = await page.request.post(imports + "commit", { headers, data: { ...data,
      preview_digest: (await preview.json()).preview_digest, idempotency_key: randomUUID(), confirmed: true } });
    expect(commit.status()).toBe(201);
    await planning.approve(product.id, { ...payload, expected_revision: 1, reservation_mode: "owner_attests_no_reservations" });
    expect(await planning.recommendation(product.id)).toMatchObject({
      status: "ready_with_recommendation", recommended_quantity: 18, calculation: { raw_gap: "17", extra_units: "1" },
    });
    const date = new Date().toISOString().slice(0, 10);
    const po = await page.request.post(catalogPath + "purchase-orders", { headers, data: {
      supplier_id: supplier.id, reference: "PO-SCENARIO", currency: "USD", order_date: date,
      expected_delivery_date: date, items: [{ product_id: product.id, ordered_quantity: 4, unit_cost: "1.0000" }],
    } });
    expect(po.status()).toBe(201);
    const poId = (await po.json()).id;
    expect((await page.request.post(catalogPath + "purchase-orders/" + poId + "/submit", { headers })).status()).toBe(200);
    const simulation = url.replace("/policies?", "/simulations?");
    const data94 = { planning_date: date, policy_revision: 2, scenarios: [{ demand_change_percent: -50 }] };
    expect((await page.request.post(simulation, { data: data94 })).status()).toBe(403);
    expect((await page.request.post(simulation + "&workspace_id=x", { headers, data: data94 })).status()).toBe(422);
    const adjusted = await planning.simulate(product.id, data94);
    expect(adjusted.baseline?.ending_net_coverage).toBe("-47");
    expect(adjusted.comparisons[0].projection.ending_net_coverage).toBe("-19");

    await page.setViewportSize({ width: 320, height: 740 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(inventoryPath);
    await setTheme(page, "Light");
    await action(page, "Test part", "View details", true);
    const detail = dialog(page, "Test part");
    await detail.getByText("28-day stock coverage", { exact: true }).press("Enter");
    await expect(detail.locator("dt").filter({ hasText: "Day 28 net" }).locator("+ dd")).toHaveText("-47");
    await detail.getByLabel("Demand change (%)").fill("50");
    await detail.getByLabel("Delivery to delay").selectOption(poId);
    await detail.getByLabel("Delay (days)").fill("3");
    await detail.getByRole("button", { name: "Try recommendation (15)" }).press("Enter");
    await detail.getByRole("button", { name: "Compare scenario" }).press("Enter");
    await expect(detail.getByText("Day 28 net change -13", { exact: false })).toBeVisible();
    await detail.getByText("Hypothetical daily coverage", { exact: true }).press("Enter");
    await expect(detail.getByRole("table").getByRole("row")).toHaveCount(29);
    expect(await detail.evaluate(node => node.scrollWidth - node.clientWidth)).toBeLessThanOrEqual(1);
    await detail.getByRole("button", { name: "Reset to baseline" }).press("Enter");
    await expect(detail.getByLabel("Demand change (%)")).toHaveValue("0");
    await expect(detail.locator("dt").filter({ hasText: "Day 28 net" }).locator("+ dd")).toHaveText("-47");
    await expect(detail.getByText("Day 28 net change", { exact: false })).toHaveCount(0);
    await page.context().clearCookies();
    expect((await page.request.post(simulation, { headers, data: data94 })).status()).toBe(401);
    expect((await page.request.get(url.replace("/policies?", "/recommendations?"))).status()).toBe(401);
    expect((await page.request.get(url)).status()).toBe(401);
  } finally {
    transport.mock.restore();
  }
});
