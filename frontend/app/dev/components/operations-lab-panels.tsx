"use client";

import { useState } from "react";
import { InventoryActivity, ReplenishmentInsights } from "@/components/dashboard/operations-panels";
import { Select } from "@/components/ui/input";
import { movementLabels, type MovementType, type ReplenishmentRecommendation, type StockMovement } from "@/lib/inventory-operations";

const recommendations = [
  {
    id: "sample-rec-1", product: { id: "strip", name: "LED workshop strip", sku: "SP-LT-104", category: "Lighting" },
    suggestedUnits: 96, priority: "high", assessedAt: "2026-11-30T09:15:00Z",
    reason: "The sample forecast exceeds current stock and inbound inventory before the next delivery.",
    method: { name: "Lead-time coverage", version: "Illustrative" },
    inputs: { onHand: 40, leadTimeDays: 7, expectedLeadTimeDemand: 124, safetyStock: 32, incomingUnits: 20 },
    evidence: [{ source: "Sample demand forecast", detail: "124 expected units over 7 days." },
      { source: "Illustrative inbound order", detail: "20 units are due within that window." }],
  },
  {
    id: "sample-rec-2", product: { id: "gloves", name: "Insulated gloves", sku: "SP-SF-207", category: "Safety" },
    suggestedUnits: 54, priority: "medium", assessedAt: "2026-11-30T09:15:00Z",
    reason: "The sample stock position falls short of lead-time demand plus the safety stock target.",
    method: { name: "Lead-time coverage" },
    inputs: { onHand: 38, leadTimeDays: 10, expectedLeadTimeDemand: 80, safetyStock: 12, incomingUnits: 0 },
    evidence: [{ source: "Sample balance", detail: "38 units on hand with no receipts due in 10 days." }],
  },
] satisfies readonly ReplenishmentRecommendation[];

const movements = [
  {
    id: "sample-move-1", product: { id: "clips", name: "Cable clips", sku: "SP-PT-314" },
    type: "received", quantity: 120, occurredAt: "2026-11-30T16:35:00Z", transactionReference: "DEMO-RCV-1042",
  },
  {
    id: "sample-move-2", product: { id: "knife", name: "Utility knife", sku: "SP-TL-116" },
    type: "shipped", quantity: -18, occurredAt: "2026-11-30T14:10:00Z", transactionReference: "DEMO-SHP-811",
  },
  {
    id: "sample-move-3", product: { id: "bin", name: "Storage bin", sku: "SP-ST-230" },
    type: "adjusted", quantity: 4, occurredAt: "2026-11-30T11:26:00Z",
  },
] satisfies readonly StockMovement[];

const previews = [
  ["ready", "Sample recommendations"], ["empty", "Empty assessment"], ["loading", "Loading"],
  ["unavailable", "Unavailable"], ["error", "Error"],
] as const;

export function ReplenishmentLab() {
  const [preview, setPreview] = useState<(typeof previews)[number][0]>("ready");
  return (
    <ReplenishmentInsights
      state={preview === "ready" || preview === "empty"
        ? { status: "ready", recommendations: preview === "ready" ? recommendations : [] }
        : { status: preview }}
      controls={
        <Select label="Replenishment preview" value={preview} onChange={(event) => {
          const selected = previews.find(([value]) => value === event.target.value);
          if (selected) setPreview(selected[0]);
        }}>
          {previews.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
      } />
  );
}

export function ActivityLab() {
  const [filter, setFilter] = useState<MovementType | "all">("all");
  return (
    <InventoryActivity movements={movements.filter(({ type }) => filter === "all" || type === filter)}
      controls={
        <Select label="Sample movement type" value={filter} onChange={(event) => {
          const value = event.target.value;
          if (value === "all" || value === "received" || value === "shipped" || value === "adjusted") setFilter(value);
        }}>
          <option value="all">All movements</option>
          {Object.entries(movementLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
      } />
  );
}
