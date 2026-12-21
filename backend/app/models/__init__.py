"""Inventory models registered on the application's declarative metadata."""

from app.models.inventory import Category, InventoryBalance, Product, StockMovement, Workspace

from app.models.sales import DailySalesObservation
from app.models.sales_import import SalesImport
from app.models.purchasing import PurchaseOrder, PurchaseOrderItem, PurchaseReceipt, PurchaseReceiptItem, Supplier, SupplierProduct

__all__ = [
    "Category", "InventoryBalance", "Product", "StockMovement", "Workspace", "DailySalesObservation", "SalesImport",
    "PurchaseOrder", "PurchaseOrderItem", "PurchaseReceipt", "PurchaseReceiptItem", "Supplier", "SupplierProduct",
]
