"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Alert, StatusBadge } from "@/components/ui/feedback";
import { FileUpload } from "@/components/ui/interactive/file-upload";
import { ScrollRegion } from "@/components/ui/scroll-region";
import { errorText } from "@/components/inventory/client";
import { csvColumns, maxCsvBytes, coverageLabels, sourceLabels, type CsvUpload, type ImportPreview } from "@/lib/sales";
import { sales } from "./client";
import type { DialogControls } from "./forms";

const rowLabels = { new: "New", identical: "Identical", conflict: "Correction required", invalid: "Invalid" } as const;
const rowTones = { new: "success", identical: "neutral", conflict: "warning", invalid: "danger" } as const;
function downloadTemplate() {
  const url = URL.createObjectURL(new Blob([csvColumns.join(",") + "\n"], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url; link.download = "stockpilot-sales-template.csv"; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function Preview({ preview }: { preview: ImportPreview }) {
  const counts = [
    ["Submitted", preview.total_rows], ["Valid", preview.valid_rows], ["Invalid", preview.invalid_rows],
    ["New", preview.new_rows], ["Identical", preview.identical_rows], ["Conflicts", preview.conflict_rows],
    ["Duplicate rows", preview.duplicate_rows], ["Matched products", preview.matched_products], ["Unmatched products", preview.unmatched_products],
    ["Explicit zeros", preview.explicit_zero_rows], ["Attested rows", preview.attested_rows],
  ];
  return <div className="sales-preview">
    <h3>Validation preview</h3>
    <p className="sales-note">{preview.filename} · {preview.date_start ?? "No valid dates"}{preview.date_end && ` to ${preview.date_end}`}</p>
    <dl className="sales-counts">{counts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    <ScrollRegion label="CSV validation results" className="sales-preview-scroll">
      <table className="sales-preview-table">
        <thead><tr>{["Row", "Product", "Date", "Units", "Source and coverage", "Result"].map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{preview.rows.map((row) => <tr key={row.row_number}>
          <td>{row.row_number}</td><td>{row.sku ?? row.product_id ?? "Unknown"}<br />{row.product_name}</td>
          <td>{row.business_date ?? "Unknown"}</td><td>{row.units_sold ?? "Unknown"} {row.base_unit}</td>
          <td>{row.source_kind && sourceLabels[row.source_kind]}<br />{row.coverage_status && coverageLabels[row.coverage_status]}<br />
            {row.attested === null ? "—" : row.attested ? "User-attested" : "Unverified"}</td>
          <td><StatusBadge tone={rowTones[row.status]}>{rowLabels[row.status]}</StatusBadge><p>{row.message}</p></td>
        </tr>)}</tbody>
      </table>
    </ScrollRegion>
    {!preview.can_commit && <Alert tone="warning">Resolve all invalid and conflicting rows before importing. Existing observations require a separate correction.</Alert>}
  </div>;
}

export function ImportDialog({ close, restore, onSaved }: DialogControls & { onSaved: (notice: string) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [validated, setValidated] = useState<{ payload: CsvUpload; preview: ImportPreview; key: string }>();
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState<"preview" | "commit">();
  const busy = useRef(false);

  async function validate() {
    if (!file || busy.current) return;
    busy.current = true;
    setPending("preview"); setError(""); setValidated(undefined); setConfirmed(false);
    try {
      let csv_text: string;
      try { csv_text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await file.arrayBuffer()); }
      catch { throw new Error("CSV must contain valid UTF-8 text."); }
      const payload = { filename: file.name, csv_text };
      const preview = await sales.preview(payload);
      setValidated({ payload, preview, key: crypto.randomUUID() });
    } catch (issue) { setError(errorText(issue)); }
    finally { busy.current = false; setPending(undefined); }
  }

  async function commit() {
    if (!validated?.preview.can_commit || !confirmed || busy.current) return;
    busy.current = true;
    setPending("commit"); setError("");
    try {
      const result = await sales.commit({ ...validated.payload, preview_digest: validated.preview.preview_digest,
        idempotency_key: validated.key, confirmed: true });
      onSaved(`Imported ${result.filename}. ${result.created_count} new observations, ${result.identical_count} identical observations retained.`);
    } catch (issue) {
      const message = errorText(issue);
      setError(message);
      if (message === "Import preview changed. Preview the CSV again.") { setValidated(undefined); setConfirmed(false); }
    } finally { busy.current = false; setPending(undefined); }
  }

  return <Dialog open onOpenChange={(open) => { if (!open && !busy.current) close(); }}>
    <DialogContent className="sales-import-dialog" title="Import daily sales" description="Upload a UTF-8 CSV of recorded customer sales. Review every row before committing."
      closeDisabled={!!pending} onCloseAutoFocus={restore} onEscapeKeyDown={(e) => { if (busy.current) e.preventDefault(); }}
      onPointerDownOutside={(e) => { if (busy.current) e.preventDefault(); }}>
      <div className="sales-dialog-stack">
        <p className="sales-note">Use exact product IDs and base units from your catalog. Maximum 500 rows and 256 KiB. Use true/false for attestation and blank quantities for unknown coverage.</p>
        <div><Button variant="outline" disabled={!!pending} onClick={downloadTemplate}>Download CSV template</Button></div>
        <fieldset disabled={!!pending}>
          <FileUpload file={file} accept={[".csv"]} maxBytes={maxCsvBytes} onChange={(next) => {
            if (busy.current) return;
            setFile(next); setValidated(undefined); setConfirmed(false); setError("");
          }} />
        </fieldset>
        <div><Button variant="secondary" loading={pending === "preview"} disabled={!file || !!pending} onClick={validate}>Preview CSV</Button></div>
        {validated && <>
          <Preview preview={validated.preview} />
          <Checkbox label="I confirm these rows and the stated coverage and attestations. Commit this import." checked={confirmed}
            disabled={!!pending || !validated.preview.can_commit} onChange={(e) => setConfirmed(e.target.checked)} />
        </>}
        {error && <Alert tone="danger">{error}</Alert>}
        <div className="inventory-form-actions">
          <Button variant="secondary" disabled={!!pending} onClick={close}>Cancel</Button>
          <Button loading={pending === "commit"} disabled={!confirmed || !validated?.preview.can_commit || !!pending} onClick={commit}>Commit import</Button>
        </div>
      </div>
    </DialogContent>
  </Dialog>;
}
