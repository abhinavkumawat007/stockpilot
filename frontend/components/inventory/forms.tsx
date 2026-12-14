"use client";

import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/input";
import type { Category, CategoryInput, Product, ProductInput } from "@/lib/inventory";
import { errorText } from "./client";

type Fields = Record<string, string>;
type Errors = Partial<Record<string, string>>;
type Result<T> = { value: T } | { errors: Errors };
type Frame = { close: () => void; restore: (event: Event) => void };

function FormDialog<T>({ title, description, children, validate, save, close, restore }: Frame & {
  title: string; description: string; children: (errors: Errors) => ReactNode;
  validate: (fields: Fields) => Result<T>; save: (value: T) => Promise<void>;
}) {
  const busy = useRef(false);
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [failure, setFailure] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy.current) return;
    const form = event.currentTarget;
    const fields = Object.fromEntries(Array.from(new FormData(form), ([key, value]) => [key, String(value)]));
    const result = validate(fields);
    setFailure("");
    if ("errors" in result) {
      setErrors(result.errors);
      const first = form.elements.namedItem(Object.keys(result.errors)[0]);
      if (first instanceof HTMLElement) first.focus();
      return;
    }
    setErrors({});
    busy.current = true;
    setPending(true);
    try {
      await save(result.value);
      close();
    } catch (error) {
      const message = errorText(error);
      if (message.includes("this SKU")) {
        setErrors({ sku: message });
        (form.elements.namedItem("sku") as HTMLInputElement | null)?.focus();
      } else if (message.includes("this name")) {
        setErrors({ name: message });
        (form.elements.namedItem("name") as HTMLInputElement | null)?.focus();
      } else if (message.startsWith("Base unit")) {
        setErrors({ base_unit: message });
        (form.elements.namedItem("base_unit") as HTMLInputElement | null)?.focus();
      } else setFailure(message);
    } finally {
      busy.current = false;
      setPending(false);
    }
  }

  return <Dialog open onOpenChange={(open) => { if (!open && !busy.current) close(); }}>
    <DialogContent className="inventory-dialog" title={title} description={description}
      closeDisabled={pending} onCloseAutoFocus={restore}
      onEscapeKeyDown={(event) => { if (busy.current) event.preventDefault(); }}
      onPointerDownOutside={(event) => { if (busy.current) event.preventDefault(); }}>
      <form className="inventory-form" onSubmit={submit} noValidate aria-busy={pending}
        onChange={(event) => {
          const field = event.target;
          if ((field instanceof HTMLInputElement || field instanceof HTMLSelectElement) && errors[field.name]) {
            setErrors({ ...errors, [field.name]: undefined });
          }
        }}>
        {children(errors)}
        {failure && <div className="inventory-span"><Alert tone="danger">{failure}</Alert></div>}
        <div className="inventory-form-actions">
          <Button variant="secondary" disabled={pending} onClick={close}>Cancel</Button>
          <Button type="submit" loading={pending}>Save {title.toLowerCase().endsWith("product") ? "product" : "category"}</Button>
        </div>
      </form>
    </DialogContent>
  </Dialog>;
}

function labelError(value: string, limit: number) {
  return !value.trim() || value.length > limit || Array.from(value).some((character) => character.charCodeAt(0) < 32 || character.charCodeAt(0) === 127)
    ? `Enter 1–${limit} characters without control characters.` : undefined;
}

function productValidation(fields: Fields): Result<ProductInput> {
  const { name, sku, category_id, base_unit, description, unit_cost, currency, reorder_threshold } = fields;
  const errors: Errors = {};
  for (const [key, value, limit] of [["name", name, 160], ["sku", sku, 80], ["base_unit", base_unit, 32]] as const) {
    const error = labelError(value, limit);
    if (error) errors[key] = error;
  }
  if (!category_id) errors.category_id = "Choose a category.";
  if (unit_cost && !/^\d{1,14}(\.\d{1,4})?$/.test(unit_cost)) errors.unit_cost = "Enter a decimal with up to four fractional digits.";
  if (!unit_cost && currency) errors.unit_cost = "Enter a unit cost or clear the currency.";
  if ((unit_cost || currency) && !/^[A-Z]{3}$/.test(currency)) errors.currency = "Enter a three-letter uppercase code.";
  if (reorder_threshold && (!/^\d+$/.test(reorder_threshold) || !Number.isSafeInteger(Number(reorder_threshold)))) {
    errors.reorder_threshold = "Enter a non-negative whole number within the inventory limit.";
  }
  return Object.keys(errors).length ? { errors } : { value: {
    name, sku, category_id, base_unit, description: description || null, unit_cost: unit_cost || null,
    currency: currency || null, reorder_threshold: reorder_threshold ? Number(reorder_threshold) : null,
  } };
}

export function ProductForm({ product, categories, save, ...frame }: Frame & {
  product?: Product; categories: Category[]; save: (value: ProductInput) => Promise<void>;
}) {
  return <FormDialog {...frame} title={product ? "Edit product" : "Add product"} save={save}
    description={product ? "Update catalog details. Stock is read-only." : "Create a catalog record. Stock stays unknown until it is recorded."}
    validate={productValidation}>{(errors) => <>
      <Input label="Product name" name="name" defaultValue={product?.name} maxLength={160} required error={errors.name} />
      <Input label="SKU" name="sku" defaultValue={product?.sku} maxLength={80} required error={errors.sku} />
      <Select label="Category" name="category_id" defaultValue={product?.category_id ?? ""} required error={errors.category_id}>
        <option value="">Choose a category</option>
        {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
      </Select>
      <Input label="Base unit" name="base_unit" defaultValue={product?.base_unit} placeholder="each" maxLength={32} required
        readOnly={product?.on_hand != null} error={errors.base_unit}
        description={product?.on_hand != null ? "Locked because stock has been recorded." : "Unit used for counts and the reorder threshold."} />
      <Input label="Unit cost" name="unit_cost" defaultValue={product?.unit_cost ?? ""} inputMode="decimal"
        placeholder="12.3400" error={errors.unit_cost} description="Optional. Up to four decimal places." />
      <Input label="Currency" name="currency" defaultValue={product?.currency ?? ""} maxLength={3}
        placeholder="USD" error={errors.currency} description="Required when a cost is supplied." />
      <Input label="Reorder threshold" name="reorder_threshold" defaultValue={product?.reorder_threshold ?? ""}
        inputMode="numeric" error={errors.reorder_threshold} description="Optional whole number in base units." />
      <Input label="Description" name="description" defaultValue={product?.description ?? ""} maxLength={4000} />
    </>}</FormDialog>;
}

export function CategoryForm({ category, save, ...frame }: Frame & {
  category?: Category; save: (value: CategoryInput) => Promise<void>;
}) {
  return <FormDialog {...frame} title={category ? "Edit category" : "Add category"} save={save}
    description="Categories group products in this workspace."
    validate={({ name, description }) => {
      const error = labelError(name, 120);
      return error ? { errors: { name: error } } : { value: { name, description: description || null } };
    }}>{(errors) => <>
      <Input label="Category name" name="name" defaultValue={category?.name} maxLength={120} required error={errors.name} />
      <Input label="Description" name="description" defaultValue={category?.description ?? ""} maxLength={4000} />
    </>}</FormDialog>;
}
