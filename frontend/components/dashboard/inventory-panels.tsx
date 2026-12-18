import type { ReactNode } from "react";
import { Info, Radar } from "lucide-react";
import { IconButton } from "@/components/ui/button";
import { Tooltip } from "@/components/ui/tooltip";
import { stockShare, type summarizeInventory } from "@/lib/inventory-health";
import { ChartCard } from "./chart-card";
import { EmptyState } from "./states";

const bands = [
  { key: "healthy", label: "Healthy" },
  { key: "low", label: "Low stock" },
  { key: "out", label: "Out of stock" },
  { key: "unknown", label: "Unknown" },
] as const;
const number = new Intl.NumberFormat("en-US");
const percentage = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 1 });

function Definition({ label, children }: { label: string; children: string }) {
  return (
    <Tooltip content={children} openOnPress>
      <IconButton label={label}><Info size={16} aria-hidden /></IconButton>
    </Tooltip>
  );
}

export function InventoryHealth({ summary, controls, loading, error }: { summary?: ReturnType<typeof summarizeInventory>; controls?: ReactNode; loading?: boolean; error?: string }) {
  return (
    <ChartCard className="overview-health" title="Inventory health" filters={controls} loading={loading} error={error}
      description={summary ? `${number.format(summary.total)} total products` : "Requires counts and stock thresholds."}
      actions={<Definition label="About inventory health">
        Healthy stock is above its reorder threshold. Low stock is positive and at or below the threshold. Zero stock is out of stock. Unknown includes unusable counts or missing thresholds for positive stock.
      </Definition>}>
      <div className="health-track" aria-hidden>
        {summary && bands.map(({ key }) => summary.counts[key] > 0 && (
          <span key={key} data-band={key} style={{ flexGrow: summary.counts[key] }} />
        ))}
      </div>
      {summary?.total === 0 ? <p className="chart-summary">No products in this catalog.</p> : (
        <dl className="health-legend">
          {(summary ? bands : bands.slice(0, 3)).map(({ key, label }) => {
            const share = summary ? stockShare(summary.counts[key], summary.total) : null;
            return (
              <div key={key}>
                <dt><span data-band={key} />{label}</dt>
                <dd>{summary && share !== null ? <>
                  <span>{number.format(summary.counts[key])}</span>
                  <span className="health-share">{share > 0 && share < .001 ? "<0.1%" : percentage.format(share)}</span>
                </> : <><span aria-hidden>—</span><span className="sr-only">No data</span></>}</dd>
              </div>
            );
          })}
        </dl>
      )}
    </ChartCard>
  );
}

export function StockoutRisk({ description, children, emptyReason }: {
  description?: string;
  children?: ReactNode;
  emptyReason?: string;
}) {
  return (
    <ChartCard className="overview-risk" title="Stockout risk" description={description}
      actions={<Definition label="About stockout risk">
        Risk assessments estimate future stockouts over a stated horizon. A low-stock product may have a different risk level once forecast demand and expected receipts are considered.
      </Definition>}
      emptyState={
        <EmptyState icon={<Radar size={36} strokeWidth={1.3} />} title="Risk not assessed"
          description={emptyReason ?? "Sales history, stock counts and supplier lead times are needed."} />
      }>
      {children}
    </ChartCard>
  );
}
