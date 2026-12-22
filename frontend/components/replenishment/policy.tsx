import { useRef, useState } from "react";
import Link from "next/link";
import { Settings2 } from "lucide-react";
import { Dialog, DialogContent, DialogTrigger } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { InventoryApiError, errorText } from "@/components/inventory/client";
import { planning } from "@/components/inventory/planning";
import type { PolicyWrite, Recommendation } from "@/lib/replenishment";

type Props = { evidence: Recommendation; refresh: (message: string) => void };

export function PolicyEditor({ evidence, refresh }: Props) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  return <Dialog open={open} onOpenChange={next => { if (!busy) setOpen(next); }}>
    <DialogTrigger asChild><Button variant="secondary"><Settings2 size={16} />Planning policy</Button></DialogTrigger>
    <DialogContent title="Planning policy" className="inventory-dialog plan-dialog" closeDisabled={busy}
      description={`Revision ${evidence.policy?.revision ?? "not approved"} · ${evidence.readiness.base_unit}`}>
      {open && <Editor evidence={evidence} refresh={refresh} busy={busy} setBusy={setBusy} />}
    </DialogContent>
  </Dialog>;
}

function Editor({ evidence: { readiness: r, policy }, refresh, busy, setBusy }: Props & {
  busy: boolean; setBusy: (pending: boolean) => void;
}) {
  const choices = r.suppliers.filter(s => s.active && s.lead_time_status === "configured");
  const [supplier, select] = useState(choices.find(s => s.supplier_id === policy?.supplier_id)?.supplier_id ?? "");
  const terms = choices.find(s => s.supplier_id === supplier);
  const [mode, changeMode] = useState<string>(policy?.reservation_mode ?? "");
  const [draft, review] = useState<Omit<PolicyWrite, "approved">>();
  const [error, setError] = useState("");
  const saving = useRef(false);
  const sameUnit = r.base_unit === policy?.base_unit;
  if (!choices.length) return <div className="plan-stack mt-4">
    <Alert tone="warning">Link an active supplier with a configured lead time before approval.</Alert>
    <Link className="plan-link" href="/dashboard/suppliers">Manage supplier terms</Link>
  </div>;

  async function approve() {
    if (!draft || saving.current) return;
    saving.current = true;
    setBusy(true);
    setError("");
    try {
      const saved = await planning.approve(r.product_id, { ...draft, approved: true });
      refresh(`Policy revision ${saved.policy?.revision} approved. Planning evidence refreshed.`);
    } catch (reason) {
      if (reason instanceof InventoryApiError && reason.status === 409) {
        refresh("Approval conflict. A newer policy or changed terms prevented this save. Review the latest revision before approving again.");
      } else setError(errorText(reason));
    } finally {
      saving.current = false;
      setBusy(false);
    }
  }

  return <>
    <form className="inventory-form" style={draft ? { display: "none" } : undefined} onSubmit={event => {
      event.preventDefault();
      if (!terms) return;
      const fields = new FormData(event.currentTarget);
      review({
        expected_revision: policy?.revision ?? 0, supplier_id: supplier, terms_updated_at: terms.terms_updated_at,
        base_unit: r.base_unit, lead_time_basis: "calendar_days", review_days: Number(fields.get("review")),
        safety_stock_units: Number(fields.get("buffer")), order_multiple: Number(fields.get("multiple")),
        reservation_mode: mode === "strict" ? "strict" : "owner_attests_no_reservations",
      });
    }}>
      <div className="inventory-span">
        <Select label="Planning supplier" value={supplier} onChange={e => select(e.target.value)} required>
          <option value="">Choose linked supplier</option>
          {choices.map(s => <option key={s.supplier_id} value={s.supplier_id}>{s.supplier_name}</option>)}
        </Select>
        {terms && <p className="sales-note mt-2">Supplier terms · {terms.lead_time_days} days · Minimum {terms.minimum_order_quantity} {r.base_unit}. <Link href="/dashboard/suppliers" className="plan-link">Manage terms</Link></p>}
      </div>
      <Select label="Lead time basis" name="basis" defaultValue={policy?.lead_time_basis === "calendar_days" ? "calendar_days" : ""} required>
        <option value="">Choose basis</option><option value="calendar_days">Calendar days</option>
      </Select>
      <Input label="Review interval (days)" name="review" type="number" required min={1} max={3650} step={1} defaultValue={policy?.review_days} />
      <Input label={`Fixed safety stock (${r.base_unit})`} name="buffer" type="number" required min={0} max={Number.MAX_SAFE_INTEGER}
        step={1} defaultValue={sameUnit ? policy?.safety_stock_units : undefined} description="Zero explicitly removes the buffer." />
      <Input label="Order multiple" name="multiple" type="number" required min={1} step={1} max={Number.MAX_SAFE_INTEGER}
        defaultValue={sameUnit ? policy?.order_multiple : undefined} description="Round positive orders up in base units." />
      <div className="inventory-span">
        <Select label="Reservation treatment" value={mode} required onChange={e => changeMode(e.target.value)}
          description="Strict mode blocks calculations until reservation evidence is available.">
          <option value="">Choose treatment</option><option value="strict">Strict</option>
          <option value="owner_attests_no_reservations">Owner declares no reservations</option>
        </Select>
      </div>
      <div className="inventory-form-actions"><Button type="submit">Review policy</Button></div>
    </form>
    {draft && terms && <form className="plan-stack mt-4" onSubmit={event => { event.preventDefault(); void approve(); }}>
      <h3 tabIndex={-1} ref={node => { if (node) node.focus(); }}>Review changes · {terms.supplier_name}</h3>
      <p>Lead time {terms.lead_time_days} calendar days · Review every {draft.review_days} days</p>
      <p>Fixed buffer {draft.safety_stock_units} {r.base_unit} · Minimum {terms.minimum_order_quantity} · Multiple {draft.order_multiple}</p>
      <p className="sales-note">Terms updated {terms.terms_updated_at}. Approval adds an owner revision. Existing purchase orders stay unchanged.</p>
      {mode === "strict" ? <Alert tone="warning">Strict reservations keep this product blocked.</Alert> :
        <Checkbox required label="I confirm this product has no reservations or allocations. Use recorded physical stock for planning." />}
      {error && <Alert tone="danger">{error}</Alert>}
      <div className="inventory-form-actions">
        <Button variant="secondary" disabled={busy} onClick={() => { review(undefined); setError(""); }}>Edit settings</Button>
        <Button type="submit" loading={busy}>Approve policy</Button>
      </div>
    </form>}
  </>;
}
