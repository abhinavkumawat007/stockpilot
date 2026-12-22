import type { ReactNode } from "react";
import { ArrowLeftRight, ChevronDown, PackageCheck } from "lucide-react";
import { StatusBadge } from "@/components/ui/feedback";
import { chartNumber } from "@/components/charts/format";
import {
  movementLabels, type ReplenishmentRecommendation, type ReplenishmentState, type StockMovement,
} from "@/lib/inventory-operations";
import { ChartCard } from "./chart-card";
import { EmptyState, ErrorState } from "./states";
import "./operations-panels.css";

const signed = new Intl.NumberFormat("en-US", { signDisplay: "exceptZero", maximumFractionDigits: 6 });
const priorities = { high: "High priority", medium: "Medium priority", low: "Low priority" } as const;
const movementTones = { opened: "neutral", received: "success", shipped: "info", adjusted: "neutral" } as const;

function Timestamp({ value }: { value: string }) {
  const instant = Date.parse(value);
  if (!Number.isFinite(instant)) return <span>Timestamp unavailable</span>;
  const utc = new Date(instant).toISOString();
  return <time dateTime={utc}>{utc.slice(0, 10)} {utc.slice(11, 16)} UTC</time>;
}

function Recommendation({ item }: { item: ReplenishmentRecommendation }) {
  const { onHand, leadTimeDays, expectedLeadTimeDemand, safetyStock, incomingUnits } = item.inputs;
  const inputs = [
    ["On hand", onHand, "units"],
    ["Supplier lead time", leadTimeDays, "days"],
    ["Expected lead-time demand", expectedLeadTimeDemand, "units"],
    ["Safety stock", safetyStock, "units"],
    ["Incoming during lead time", incomingUnits, "units"],
  ] as const;
  return (
    <li className="operations-row">
      <div className="operations-row-main">
        <div>
          <h3>{item.product.name}</h3>
          <p className="operations-meta">{item.product.sku} · {item.product.category}</p>
        </div>
        <strong className="operations-quantity">{chartNumber(item.suggestedUnits)} units</strong>
      </div>
      <div className="operations-row-meta">
        <StatusBadge tone={item.priority === "high" ? "warning" : item.priority === "medium" ? "info" : "neutral"}>
          {priorities[item.priority]}
        </StatusBadge>
        <span>Assessed <Timestamp value={item.assessedAt} /></span>
      </div>
      <details className="operations-evidence">
        <summary>
          <ChevronDown size={14} aria-hidden /> Reason and evidence<span className="sr-only"> for {item.product.name}</span>
        </summary>
        <p>{item.reason}</p>
        <p className="operations-meta">Method · {item.method.name}{item.method.version && ` (${item.method.version})`}</p>
        <dl>
          {inputs.map(([label, value, unit]) => (
            <div key={label}><dt>{label}</dt><dd>{value === null ? "Unavailable" : `${chartNumber(value)} ${unit}`}</dd></div>
          ))}
        </dl>
        {item.evidence.length > 0 && (
          <ul className="operations-sources" aria-label="Supporting evidence">
            {item.evidence.map(({ source, detail }) => <li key={source + detail}><strong>{source}</strong> · {detail}</li>)}
          </ul>
        )}
      </details>
    </li>
  );
}

export function ReplenishmentInsights({ state, controls }: { state?: ReplenishmentState; controls?: ReactNode }) {
  const recommendations = state?.status === "ready" ? state.recommendations : undefined;
  return (
    <ChartCard title="Replenishment insights" filters={controls} loading={state?.status === "loading"}
      emptyState={<EmptyState icon={<PackageCheck size={23} />} title="Product reorder planning"
        description="Open Replenishment to check stock, supplier terms and policy approval for a product." />}>
      {state?.status === "error" ? (
        <ErrorState title="Unable to load suggestions" description="Replenishment assessments are temporarily unavailable." />
      ) : recommendations && (
        recommendations.length ? (
          <ul className="operations-list" aria-label="Replenishment recommendations">
            {recommendations.map((item) => <Recommendation key={item.id} item={item} />)}
          </ul>
        ) : <EmptyState title="No recommendations" description="No suggestions were returned for this assessment." />
      )}
    </ChartCard>
  );
}

export function InventoryActivity({ movements, controls, loading, error, historyLink }: {
  movements?: readonly StockMovement[];
  controls?: ReactNode;
  loading?: boolean;
  error?: string;
  historyLink?: ReactNode;
}) {
  return (
    <ChartCard title="Recent inventory activity" filters={controls} actions={historyLink} loading={loading} error={error}
      emptyState={<EmptyState icon={<ArrowLeftRight size={22} />} title="No movement history"
        description="Receipts, shipments and stock adjustments will appear here once recorded." />}>
      {movements && (movements.length ? (
        <ul className="operations-list" aria-label="Inventory movements">
          {movements.map((movement) => (
            <li className="operations-row" key={movement.id}>
              <div className="operations-row-main">
                <div>
                  <h3>{movement.product.name}</h3>
                  <p className="operations-meta">{movement.product.sku}</p>
                </div>
                <strong className="operations-quantity">{movement.type === "opened" ? chartNumber(movement.quantity) : signed.format(movement.quantity)} {movement.baseUnit ?? "units"}</strong>
              </div>
              <div className="operations-row-meta">
                <StatusBadge tone={movementTones[movement.type]}>{movementLabels[movement.type]}</StatusBadge>
                <Timestamp value={movement.occurredAt} />
                {movement.transactionReference && <span>Ref {movement.transactionReference}</span>}
                {movement.purchaseOrderReference && <span>Order {movement.purchaseOrderReference}</span>}
                {movement.purchaseReceiptReference && movement.purchaseReceiptReference !== movement.transactionReference &&
                  <span>Receipt {movement.purchaseReceiptReference}</span>}
              </div>
              {movement.reason && <details className="operations-evidence">
                <summary><ChevronDown size={14} aria-hidden /> Movement details<span className="sr-only"> for {movement.product.name}</span></summary>
                <p>{movement.reason}</p>
              </details>}
            </li>
          ))}
        </ul>
      ) : <EmptyState title={historyLink ? "No movement history" : "No matching movements"}
        description={historyLink ? "Opening counts and posted stock movements will appear here." : "Choose another movement type to see more records."} />)}
    </ChartCard>
  );
}
