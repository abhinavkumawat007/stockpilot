"use client";

import { useCallback, useMemo, useRef, useState, type ReactNode } from "react";
import dynamic from "next/dynamic";
import { Boxes, FolderTree, MoreHorizontal, Plus, Trash2 } from "lucide-react";
import type { ColumnDef, RowSelectionState } from "@tanstack/react-table";
import { PageHeader } from "@/components/dashboard";
import { EmptyState, ErrorState } from "@/components/dashboard/states";
import { DataTable } from "@/components/data-table/data-table";
import type { DataTableQuery } from "@/components/data-table/types";
import { Button, IconButton } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Alert, StatusBadge } from "@/components/ui/feedback";
import { ConfirmDialog } from "@/components/ui/interactive/confirm-dialog";
import { DropdownMenu, type DropdownEntry } from "@/components/ui/interactive/dropdown-menu";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ToastProvider, useToast } from "@/components/ui/toast";
import { productInUse, type Category, type MovementType, type Product, type ProductDeletion } from "@/lib/inventory";
import { classifyStock } from "@/lib/inventory-health";
import { catalog, categoryOptions, errorText, getWorkspace, InventoryApiError } from "./client";
import { CategoryForm, ProductForm } from "./forms";
import { useRead, useTable } from "./queries";
import { MovementHistory, type HistoryProduct } from "./history";
import { StockForm, stockActions } from "./stock-form";

const CoveragePanel = dynamic(() => import("./coverage-panel").then(m => m.CoveragePanel));

const number = new Intl.NumberFormat("en-US");
const stockBand = (row: Product) => classifyStock({ onHand: row.on_hand, reorderThreshold: row.reorder_threshold });
const labels = { healthy: "Healthy", low: "Low stock", out: "Out of stock", unknown: "Unknown" } as const;
const tones = { healthy: "success", low: "warning", out: "danger", unknown: "neutral" } as const;
const rowId = (row: { id: string }) => row.id;
const rowName = (row: { name: string }) => row.name;

function queryString(query: DataTableQuery, products: boolean) {
  const params = new URLSearchParams({
    q: query.globalFilter.slice(0, 160),
    page: String(query.pagination.pageIndex + 1), page_size: String(query.pagination.pageSize),
  });
  if (products) {
    const category = query.columnFilters.find(({ id }) => id === "category")?.value;
    const status = query.columnFilters.find(({ id }) => id === "status")?.value;
    if (typeof category === "string") params.set("category_id", category);
    params.set("status", status === "active" || status === "archived" ? status : "all");
    const sort = query.sorting[0];
    if (sort && (sort.id === "sku" || sort.id === "name" || sort.id === "updated_at")) {
      params.set("sort_by", sort.id);
      params.set("sort_direction", sort.desc ? "desc" : "asc");
    }
  }
  return params.toString();
}

type RowAction = Omit<Exclude<DropdownEntry, { separator: true }>, "onSelect"> & {
  onSelect: (trigger: HTMLButtonElement | null) => void;
};

function Actions({ label, entries }: { label: string; entries: (RowAction | { id: string; separator: true })[] }) {
  const trigger = useRef<HTMLButtonElement>(null);
  return <DropdownMenu openOnClick trigger={<IconButton ref={trigger} label={label}><MoreHorizontal size={17} aria-hidden /></IconButton>}
    items={entries.map((entry) => entry.separator ? entry : { ...entry, onSelect: () => entry.onSelect(trigger.current) })} />;
}

type DialogChoice = { kind: "add" }
  | { kind: "deleteProduct"; product: Product }
  | { kind: "archive"; product: Product }
  | { kind: "view" | "edit" | "restore" | "delete"; id: string; name: string }
  | { kind: "stock"; id: string; movement: MovementType };
type OpenDialog = (choice: DialogChoice, origin: HTMLElement | null) => void;

function useInventoryDialog(setChoice: (value: DialogChoice | undefined) => void) {
  const origin = useRef<HTMLElement | null>(null);
  const fallback = useRef<HTMLButtonElement>(null);
  const open = useCallback<OpenDialog>((next, trigger) => {
    origin.current = trigger;
    setChoice(next);
  }, [setChoice]);
  const restore = useCallback((event: Event) => {
    event.preventDefault();
    requestAnimationFrame(() => {
      const target = origin.current?.isConnected ? origin.current : fallback.current;
      target?.focus({ preventScroll: true });
    });
  }, []);
  const registerFallback = useCallback((element: HTMLButtonElement | null) => { fallback.current = element; }, []);
  return { open, close: () => setChoice(undefined), restore, registerFallback };
}

function ProductDetails({ product }: { product: Product }) {
  const fields = [
    ["SKU", product.sku], ["Category", product.category_name], ["Base unit", product.base_unit],
    ["Unit cost", product.unit_cost === null ? "Unknown" : `${product.currency} ${product.unit_cost}`],
    ["Reorder threshold", product.reorder_threshold === null ? "Unknown" : number.format(product.reorder_threshold)],
    ["On hand", product.on_hand === null ? "Unknown" : number.format(product.on_hand)],
    ["Inventory status", labels[stockBand(product)]], ["Catalog status", product.is_active ? "Active" : "Archived"],
  ];
  return <><dl className="inventory-details">{fields.map(([label, value]) =>
    <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    {product.description && <p className="inventory-description">{product.description}</p>}</>;
}

const loadProduct = catalog.product;
const loadCategory = catalog.category;

function RecordDialog<T>({ title, id, load, close, restore, children }: {
  title: string; id: string; load: (id: string, signal: AbortSignal) => Promise<T>;
  close: () => void; restore: (event: Event) => void; children: (row: T) => ReactNode;
}) {
  const [attempt, retry] = useState(0);
  const dismissed = useRef(false);
  const result = useRead(id, attempt, load);
  if (result?.data) return children(result.data);
  if (!result?.error) return <p className="inventory-description" role="status">Loading record…</p>;
  return <Dialog open onOpenChange={(isOpen) => {
    if (!isOpen) { dismissed.current = true; close(); }
  }}>
    <DialogContent title={title} onCloseAutoFocus={(event) => {
      if (dismissed.current) restore(event);
      else event.preventDefault();
    }}>
      <ErrorState title="Could not load record" description={result.error}
        action={<Button variant="secondary" onClick={() => retry((value) => value + 1)}>Retry</Button>} />
    </DialogContent>
  </Dialog>;
}

type ConflictState = { message: string; code?: string; canArchive?: boolean; blocked: boolean };

function DeleteProduct({ product, close, restore, archive, reconcile, deleted }: {
  product: Product; close: () => void; restore: (event: Event) => void;
  archive: () => void; reconcile: () => void; deleted: (result: ProductDeletion) => void;
}) {
  const [sku, setSku] = useState("");
  const [acknowledgeUnknown, setAcknowledgeUnknown] = useState(false);
  const [failure, setFailure] = useState<ConflictState>();
  const switching = useRef(false);
  const unknownStock = product.on_hand === null;
  const positiveStock = product.on_hand !== null && product.on_hand > 0;
  const needsReconcile = positiveStock || failure?.code === "positive_stock";
  const showArchive = !needsReconcile && product.is_active && failure?.code !== "pending_purchase_orders"
    && (failure?.code === "protected_records" || failure?.code === "supplier_links_exist" || failure?.message === productInUse)
    && failure?.canArchive !== false;
  const canConfirm = sku === product.sku && !positiveStock && (!unknownStock || acknowledgeUnknown)
    && !(failure?.blocked && failure.code !== "unknown_stock_acknowledgement_required");
  return <ConfirmDialog open destructive title="Delete product permanently?"
    description="Only unused products with no sales, stock movements, purchase orders, receipts, replenishment policies, supplier links, or positive stock can be permanently deleted. Products with business history must be archived instead."
    onOpenChange={(open) => { if (!open) close(); }}
    onCloseAutoFocus={(event) => switching.current ? event.preventDefault() : restore(event)}
    confirmLabel="Delete product" confirmDisabled={!canConfirm}
    errorMessage={failure?.message}
    onConfirm={async () => {
      try {
        deleted(await catalog.deleteProduct(product.id, sku, unknownStock && acknowledgeUnknown));
      } catch (error) {
        if (error instanceof InventoryApiError) {
          setFailure({
            message: errorText(error),
            code: error.code,
            canArchive: error.canArchive,
            blocked: error.status === 409 && error.code !== "sku_mismatch",
          });
        } else {
          setFailure({ message: errorText(error), blocked: false });
        }
        throw error;
      }
    }}>
    {(pending) => <div className="mt-4 grid gap-3 wrap-anywhere [&_p]:whitespace-pre-wrap">
      <p className="font-medium">{product.name}</p>
      <p className="text-caption text-muted-foreground">
        Current stock: {unknownStock ? "Unknown (not confirmed zero)" : `${number.format(product.on_hand ?? 0)} ${product.base_unit}`}
      </p>
      {positiveStock && <Alert tone="warning">
        Positive stock must be reconciled to zero using stock adjustment before deleting this product.
      </Alert>}
      {unknownStock && <Checkbox
        label="I understand this product has an unknown inventory balance (not confirmed zero)."
        checked={acknowledgeUnknown}
        onChange={(event) => {
          setAcknowledgeUnknown(event.target.checked);
          if (failure?.code === "unknown_stock_acknowledgement_required") setFailure(undefined);
        }}
        disabled={pending || (failure?.blocked && failure.code !== "unknown_stock_acknowledgement_required")}
      />}
      {!positiveStock && <Input label="Confirm SKU" description={`Type the exact SKU: ${product.sku}`} value={sku}
        onChange={(event) => setSku(event.target.value)}
        disabled={pending || (failure?.blocked && failure.code !== "unknown_stock_acknowledgement_required")}
        autoComplete="off" autoCapitalize="none" spellCheck={false} />}
      {failure?.code === "pending_purchase_orders" && <Alert tone="warning">
        Receive or cancel all outstanding purchase order quantities before deleting or archiving this product.
      </Alert>}
      {needsReconcile && product.is_active && <Button variant="secondary"
        onClick={() => { switching.current = true; reconcile(); }}>Reconcile stock</Button>}
      {showArchive && <Button variant="secondary"
        onClick={() => { switching.current = true; archive(); }}>Archive product</Button>}
    </div>}
  </ConfirmDialog>;
}

function ArchiveProduct({ product, close, restore, reconcile, archived }: {
  product: Product; close: () => void; restore: (event: Event) => void;
  reconcile: () => void; archived: () => void;
}) {
  const [acknowledgeUnknown, setAcknowledgeUnknown] = useState(false);
  const [failure, setFailure] = useState<ConflictState>();
  const switching = useRef(false);
  const unknownStock = product.on_hand === null;
  const positiveStock = product.on_hand !== null && product.on_hand > 0;
  const needsReconcile = positiveStock || failure?.code === "positive_stock";
  return <ConfirmDialog open destructive title="Archive product"
    description={`Archive ${product.name}? Its inventory history, supplier links, sales, and purchase history will be preserved. Archiving requires zero stock (or acknowledged unknown stock) and no pending purchase orders.`}
    onOpenChange={(open) => { if (!open) close(); }}
    onCloseAutoFocus={(event) => switching.current ? event.preventDefault() : restore(event)}
    confirmLabel="Archive" confirmDisabled={positiveStock || (unknownStock && !acknowledgeUnknown) || Boolean(failure?.blocked && failure.code !== "unknown_stock_acknowledgement_required")}
    errorMessage={failure?.message}
    onConfirm={async () => {
      try {
        await catalog.archive(product.id, unknownStock && acknowledgeUnknown);
        archived();
      } catch (error) {
        if (error instanceof InventoryApiError) {
          setFailure({
            message: errorText(error),
            code: error.code,
            canArchive: error.canArchive,
            blocked: error.status === 409,
          });
        } else {
          setFailure({ message: errorText(error), blocked: false });
        }
        throw error;
      }
    }}>
    {(pending) => <div className="mt-4 grid gap-3 wrap-anywhere [&_p]:whitespace-pre-wrap">
      <p className="text-caption text-muted-foreground">
        Current stock: {unknownStock ? "Unknown (not confirmed zero)" : `${number.format(product.on_hand ?? 0)} ${product.base_unit}`}
      </p>
      {positiveStock && <Alert tone="warning">
        Positive stock must be reconciled to zero using stock adjustment before archiving this product.
      </Alert>}
      {unknownStock && <Checkbox
        label="I understand this product has an unknown inventory balance (not confirmed zero) and will remain unknown while archived."
        checked={acknowledgeUnknown}
        onChange={(event) => {
          setAcknowledgeUnknown(event.target.checked);
          if (failure?.code === "unknown_stock_acknowledgement_required") setFailure(undefined);
        }}
        disabled={pending}
      />}
      {failure?.code === "pending_purchase_orders" && <Alert tone="warning">
        Receive or cancel all outstanding purchase order quantities before archiving this product.
      </Alert>}
      {needsReconcile && <Button variant="secondary"
        onClick={() => { switching.current = true; reconcile(); }}>Reconcile stock</Button>}
    </div>}
  </ConfirmDialog>;
}

function Products({ categories, manageCategories, version, refresh, workspaceId, showHistory, clearHistory }: {
  clearHistory: (id: string) => void;
  categories: Category[]; manageCategories: () => void; version: number; refresh: () => void;
  workspaceId: string; showHistory: (product: HistoryProduct) => void;
}) {
  const table = useTable((query) => queryString(query, true), version, catalog.products);
  const [choice, setChoice] = useState<DialogChoice>();
  const { open, close, restore, registerFallback } = useInventoryDialog(setChoice);
  const notice = useToast();
  const [selection, setSelection] = useState<RowSelectionState>({});
  const [conflict, setConflict] = useState("");
  const add = <Button ref={registerFallback} onClick={(event) => categories.length
    ? open({ kind: "add" }, event.currentTarget) : manageCategories()}>
    <Plus size={17} aria-hidden /> {categories.length ? "Add product" : "Create a category first"}
  </Button>;
  const cols = useMemo<ColumnDef<Product>[]>(() => [
    { accessorKey: "name", header: "Product", enableHiding: false, cell: ({ row }) =>
      <div className="inventory-name"><strong>{row.original.name}</strong><span>{row.original.base_unit}</span></div> },
    { accessorKey: "sku", header: "SKU" },
    { id: "category", accessorKey: "category_name", header: "Category", enableSorting: false },
    { id: "cost", header: "Unit cost", enableSorting: false, cell: ({ row: { original: item } }) =>
      item.unit_cost === null ? "Unknown" : `${item.currency} ${item.unit_cost}` },
    { id: "threshold", header: "Reorder at", enableSorting: false, cell: ({ row }) =>
      row.original.reorder_threshold === null ? "Unknown" : number.format(row.original.reorder_threshold) },
    { id: "stock", header: "On hand", enableSorting: false, cell: ({ row }) =>
      row.original.on_hand === null ? "Unknown" : number.format(row.original.on_hand) },
    { id: "health", header: "Inventory", enableSorting: false, cell: ({ row }) => {
      const band = stockBand(row.original);
      return <StatusBadge tone={tones[band]}>{labels[band]}</StatusBadge>;
    } },
    { id: "status", accessorFn: (row) => row.is_active ? "active" : "archived", header: "Status", enableSorting: false,
      cell: ({ row }) => <StatusBadge tone={row.original.is_active ? "success" : "neutral"}>{row.original.is_active ? "Active" : "Archived"}</StatusBadge> },
    { id: "actions", header: "Actions", enableHiding: false, cell: ({ row: { original: item } }) => {
      const action = item.is_active ? "archive" : "restore";
      const movements: MovementType[] = item.on_hand === null ? ["opened"] : ["received", "shipped", "adjusted"];
      const stockItems = item.is_active ? movements.map((movement): RowAction => ({
        id: movement, label: stockActions[movement], onSelect: (trigger) => open({ kind: "stock", id: item.id, movement }, trigger),
      })) : [];
      return <Actions label={`Actions for ${item.name}`} entries={[
        { id: "view", label: "View details", onSelect: (trigger) => open({ kind: "view", id: item.id, name: item.name }, trigger) },
        { id: "edit", label: "Edit product", onSelect: (trigger) => open({ kind: "edit", id: item.id, name: item.name }, trigger) },
        ...stockItems,
        { id: action, label: item.is_active ? "Archive product" : "Restore product",
          onSelect: (trigger) => {
            setConflict("");
            if (item.is_active) open({ kind: "archive", product: item }, trigger);
            else open({ kind: "restore", id: item.id, name: item.name }, trigger);
          } },
        { id: "delete-divider", separator: true },
        { id: "delete", label: "Delete product", icon: <Trash2 size={16} />, destructive: true,
          onSelect: (trigger) => open({ kind: "deleteProduct", product: item }, trigger) },
      ]} />;
    } },
  ], [open]);
  const filtered = Boolean(table.server.query.globalFilter || table.server.query.columnFilters.length);
  return <>
    <div className="inventory-section-head"><p>Manage catalog records and review current stock.</p>{add}</div>
    {table.data.length > 0 && !table.loading && <p className="inventory-scroll-hint">Scroll the table sideways for stock and actions.</p>}
    <DataTable label="Products" columns={cols} getRowId={rowId} getRowLabel={rowName}
      {...table} selection={{ value: selection, onChange: setSelection }} onRetry={refresh}
      filters={[
        { columnId: "category", label: "Filter by category", options: categories.map(({ id, name }) => ({ value: id, label: name })) },
        { columnId: "status", label: "Filter by status", options: [{ value: "active", label: "Active" }, { value: "archived", label: "Archived" }] },
      ]}
      emptyState={!filtered ? <EmptyState icon={<Boxes size={26} />} title="No products yet"
        description={categories.length ? "Add your first product to this catalog." : "Create a category before adding your first product."}
        action={<Button onClick={(event) => categories.length ? open({ kind: "add" }, event.currentTarget) : manageCategories()}>
          {categories.length ? "Add your first product" : "Go to categories"}</Button>} /> : undefined}
    />
    {choice?.kind === "add" && <ProductForm close={close} restore={restore} categories={categories} save={async (payload) => {
      await catalog.saveProduct(payload); notice({ title: "Product added", tone: "success" }); refresh();
    }} />}
    {(choice?.kind === "edit" || choice?.kind === "view") &&
      <RecordDialog close={close} restore={restore} id={choice.id} load={loadProduct} title={choice.kind === "edit" ? "Edit product" : "Product details"}>
        {(item) => choice.kind === "edit" ?
          <ProductForm close={close} restore={restore} categories={categories} product={item} save={async (payload) => {
            await catalog.saveProduct(payload, item.id); notice({ title: "Product updated", tone: "success" }); refresh();
          }} /> :
          <Dialog open onOpenChange={(isOpen) => { if (!isOpen) close(); }}>
            <DialogContent title={item.name} description="Catalog and inventory details" onCloseAutoFocus={restore}>
              <ProductDetails product={item} />
              <CoveragePanel product={item.id} />
              <div className="inventory-detail-actions"><Button variant="secondary" onClick={() => showHistory(item)}>
                View stock history
              </Button></div>
            </DialogContent>
          </Dialog>}
      </RecordDialog>}
    {choice?.kind === "stock" &&
      <RecordDialog id={choice.id} load={loadProduct} title={stockActions[choice.movement]} close={close} restore={restore}>
        {(item) => <StockForm kind={choice.movement} product={item} workspaceId={workspaceId} restore={restore}
          close={(unconfirmed) => { close(); if (unconfirmed) refresh(); }}
          onPosted={(movement) => {
            notice({ title: "Stock movement recorded", description: `Stock after posting: ${number.format(movement.on_hand_after)} ${item.base_unit}.`, tone: "success" });
            close();
            refresh();
          }} />}
      </RecordDialog>}
    {choice?.kind === "deleteProduct" && <DeleteProduct product={choice.product} close={close} restore={restore}
      archive={() => {
        setConflict("");
        setChoice({ kind: "archive", product: choice.product });
      }}
      reconcile={() => {
        setChoice({ kind: "stock", id: choice.product.id, movement: "adjusted" });
      }}
      deleted={() => {
        setSelection((current) => Object.fromEntries(Object.entries(current).filter(([id]) => id !== choice.product.id)));
        notice({ title: "Product permanently deleted", tone: "success" });
        clearHistory(choice.product.id);
        refresh();
      }} />}
    {choice?.kind === "archive" && <ArchiveProduct product={choice.product} close={close} restore={restore}
      reconcile={() => {
        setChoice({ kind: "stock", id: choice.product.id, movement: "adjusted" });
      }}
      archived={() => {
        setSelection((current) => Object.fromEntries(Object.entries(current).filter(([id]) => id !== choice.product.id)));
        notice({ title: "Product archived", tone: "success" });
        refresh();
      }} />}
    {choice?.kind === "restore" &&
      <ConfirmDialog open onOpenChange={(isOpen) => { if (!isOpen) close(); }} onCloseAutoFocus={restore}
        title="Restore product"
        description={`Return ${choice.name} to the active catalog?`}
        confirmLabel="Restore"
        errorMessage={conflict} onConfirm={async () => {
          try {
            await catalog.restore(choice.id);
            setSelection((current) => Object.fromEntries(Object.entries(current).filter(([id]) => id !== choice.id)));
            notice({ title: "Product restored", tone: "success" }); refresh();
          } catch (error) { setConflict(errorText(error)); throw error; }
        }} />}
  </>;
}

function Categories({ version, refresh }: { version: number; refresh: () => void }) {
  const table = useTable((query) => queryString(query, false), version, catalog.categories);
  const [choice, setChoice] = useState<DialogChoice>();
  const { open, close, restore, registerFallback } = useInventoryDialog(setChoice);
  const notice = useToast();
  const [conflict, setConflict] = useState("");
  const cols = useMemo<ColumnDef<Category>[]>(() => [
    { accessorKey: "name", header: "Category", enableSorting: false, enableHiding: false },
    { accessorKey: "description", header: "Description", enableSorting: false, cell: ({ row }) => row.original.description || "—" },
    { id: "actions", header: "Actions", enableHiding: false, cell: ({ row: { original: item } }) =>
      <Actions label={`Actions for ${item.name}`} entries={[
        { id: "edit", label: "Edit category", onSelect: (trigger) => open({ kind: "edit", id: item.id, name: item.name }, trigger) },
        { id: "delete", label: "Delete category", destructive: true,
          onSelect: (trigger) => { setConflict(""); open({ kind: "delete", id: item.id, name: item.name }, trigger); } },
      ]} /> },
  ], [open]);
  return <>
    <div className="inventory-section-head"><p>Group products by how your workspace organizes stock.</p>
      <Button ref={registerFallback} onClick={(event) => open({ kind: "add" }, event.currentTarget)}>
        <Plus size={17} aria-hidden /> Add category</Button>
    </div>
    <DataTable label="Categories" columns={cols} getRowId={rowId} selectable={false} {...table} onRetry={refresh}
      emptyState={!table.server.query.globalFilter ? <EmptyState icon={<FolderTree size={26} />} title="No categories yet"
        description="Create a category to start adding products." /> : undefined} />
    {choice?.kind === "add" && <CategoryForm close={close} restore={restore} save={async (payload) => {
      await catalog.saveCategory(payload); notice({ title: "Category added", tone: "success" }); refresh();
    }} />}
    {choice?.kind === "edit" &&
      <RecordDialog close={close} restore={restore} id={choice.id} load={loadCategory} title="Edit category">
        {(item) => <CategoryForm close={close} restore={restore} category={item} save={async (payload) => {
          await catalog.saveCategory(payload, item.id); notice({ title: "Category updated", tone: "success" }); refresh();
        }} />}
      </RecordDialog>}
    {choice?.kind === "delete" && <ConfirmDialog open onOpenChange={(isOpen) => { if (!isOpen) close(); }}
      onCloseAutoFocus={restore} title="Delete category" description={`Delete ${choice.name}? Only unused categories can be deleted.`}
      destructive confirmLabel="Delete category" errorMessage={conflict} onConfirm={async () => {
        try {
          await catalog.deleteCategory(choice.id); notice({ title: "Category deleted", tone: "success" }); refresh();
        } catch (error) { setConflict(errorText(error)); throw error; }
      }} />}
  </>;
}

function CatalogWorkspace({ initialTab }: { initialTab: "products" | "history" }) {
  const [tab, setTab] = useState<string>(initialTab);
  const [historyProduct, setHistoryProduct] = useState<HistoryProduct>();
  const historyTab = useRef<HTMLButtonElement>(null);
  const [version, setVersion] = useState(0);
  const [workspaceAttempt, setWorkspaceAttempt] = useState(0);
  const workspace = useRead("", workspaceAttempt, getWorkspace);
  const options = useRead("", version, categoryOptions, 0, true);
  const refresh = () => setVersion((value) => value + 1);
  return <div className="inventory-workspace">
    <PageHeader title="Inventory" description="Manage the products and categories in your workspace." />
    {workspace?.error ? <ErrorState title="Could not connect to inventory" description={workspace.error}
      action={<Button variant="secondary" onClick={() => { setWorkspaceAttempt((value) => value + 1); refresh(); }}>Retry</Button>} />
      : !workspace?.data ? <p role="status" className="inventory-description">Opening inventory workspace…</p> :
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList aria-label="Inventory views">
          <TabsTrigger value="products">Products</TabsTrigger>
          <TabsTrigger value="categories">Categories</TabsTrigger>
          <TabsTrigger value="history" ref={historyTab}>History</TabsTrigger>
        </TabsList>
        <TabsContent value="products">
          {options?.error ? <ErrorState title="Could not load category options" description={options.error}
            action={<Button variant="secondary" onClick={refresh}>Retry</Button>} /> :
            options?.data ? <Products categories={options.data} workspaceId={workspace.data.id}
              clearHistory={(id) => setHistoryProduct(current => current?.id === id ? undefined : current)} showHistory={(product) => {
              setHistoryProduct(product);
              setTab("history");
              requestAnimationFrame(() => historyTab.current?.focus());
            }} manageCategories={() => {
              setTab("categories");
              requestAnimationFrame(() => document.querySelector<HTMLButtonElement>('[role="tabpanel"] .inventory-section-head button')?.focus());
            }} version={version} refresh={refresh} /> :
              <p role="status" className="inventory-description">Loading category options…</p>}
        </TabsContent>
        <TabsContent value="categories"><Categories version={version} refresh={refresh} /></TabsContent>
        <TabsContent value="history">
          <MovementHistory key={historyProduct?.id ?? "all"} product={historyProduct} clearProduct={() => {
            setHistoryProduct(undefined);
            historyTab.current?.focus();
          }} version={version} refresh={refresh} />
        </TabsContent>
      </Tabs>}
  </div>;
}

export function InventoryWorkspace({ initialTab = "products" }: { initialTab?: "products" | "history" }) {
  return <ToastProvider><CatalogWorkspace key={initialTab} initialTab={initialTab} /></ToastProvider>;
}
