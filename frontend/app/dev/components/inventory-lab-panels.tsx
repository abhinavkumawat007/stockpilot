import { HorizontalBarChart } from "@/components/charts/horizontal-bar-chart";
import { chartDate } from "@/components/charts/format";
import { InventoryHealth, StockoutRisk } from "@/components/dashboard/inventory-panels";
import { Select } from "@/components/ui/input";
import {
  summarizeInventory, summarizeRisk, type RiskAssessment, type RiskSnapshot, type StockReading,
} from "@/lib/inventory-health";

const categories = ["Tools", "Lighting", "Safety", "Parts", "Storage"]
  .map((name, index) => ({ id: String(index), name }));
const highCounts = [4, 7, 3, 5, 2];

export type InventoryPreview = "assessed" | "partial" | "empty" | "unavailable";

export function inventoryLabPanels(preview: InventoryPreview, change: (preview: InventoryPreview) => void, october: boolean) {
  const low = october ? 19 : 26;
  const out = october ? 5 : 6;
  const partial = preview === "partial";
  const stock: StockReading[] = preview === "empty" ? [] : Array.from({ length: 216 + low + out }, (_, index) => ({
    id: `sample-stock-${index}`,
    categoryId: String(index % categories.length),
    onHand: partial && index === 1 ? null : index < 216 ? 60 : index < 216 + low ? 8 : 0,
    reorderThreshold: partial && index === 0 ? null : 10,
  }));
  const snapshot: RiskSnapshot = {
    assessedOn: october ? "2026-10-31" : "2026-11-30",
    horizonDays: 14,
    assessments: stock.map(({ id, categoryId }, index): RiskAssessment =>
      partial && (categoryId === "4" || index % 3 === 0)
        ? { productId: id, status: "unassessed", reason: "Sample supplier lead time unavailable" }
        : {
          productId: id, status: "assessed",
          level: Math.floor(index / categories.length) < highCounts[Number(categoryId)] ? "high" : "low",
          evidence: [{ source: "demand-forecast", reference: "Illustrative assessment fixture" }],
        }),
  };
  const risk = preview === "unavailable" ? undefined : summarizeRisk(stock, categories, snapshot);
  const controls = (
    <Select label="Health and risk sample" value={preview} onChange={(event) => {
      const value = event.target.value;
      if (value === "assessed" || value === "partial" || value === "empty" || value === "unavailable") change(value);
    }}>
      <option value="assessed">Complete sample</option>
      <option value="partial">Partial sample</option>
      <option value="empty">Empty sample catalog</option>
      <option value="unavailable">Unavailable sample</option>
    </Select>
  );

  return {
    healthPanel: <InventoryHealth summary={preview === "unavailable" ? undefined : summarizeInventory(stock)} controls={controls} />,
    riskPanel: (
      <StockoutRisk description={risk?.assessed
        ? `${chartDate(Date.parse(snapshot.assessedOn))} · ${snapshot.horizonDays}-day outlook` : undefined}
        emptyReason={risk?.total === 0 ? "No products in this sample catalog." : undefined}>
        {risk && risk.assessed > 0 && (
          <HorizontalBarChart
            summary={`Sample assessments cover ${risk.assessed} of ${risk.total} products`}
            valueLabel="High-risk products" detailLabel="Assessment coverage"
            data={risk.categories.map(({ label, high, assessed, total }) => ({
              label, value: assessed ? high : null, detail: `${assessed} of ${total} assessed`,
            }))} />
        )}
      </StockoutRisk>
    ),
  };
}
