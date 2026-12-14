import { PurchaseOrdersWorkspace } from "@/components/purchasing/orders";
import { PurchasingPage } from "@/components/purchasing/workspace-page";
import "../dashboard.css";
import "../inventory/inventory.css";
import "./purchasing.css";

export const metadata = { title: "Purchase Orders", robots: { index: false, follow: false } };

export default function PurchaseOrdersPage() {
  return <PurchasingPage title="Purchase Orders"><PurchaseOrdersWorkspace /></PurchasingPage>;
}
