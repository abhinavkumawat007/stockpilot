import { SuppliersWorkspace } from "@/components/purchasing/suppliers";
import { PurchasingPage } from "@/components/purchasing/workspace-page";
import "../dashboard.css";
import "../inventory/inventory.css";
import "../purchase-orders/purchasing.css";

export const metadata = { title: "Suppliers", robots: { index: false, follow: false } };

export default function SuppliersPage() {
  return <PurchasingPage title="Suppliers"><SuppliersWorkspace /></PurchasingPage>;
}
