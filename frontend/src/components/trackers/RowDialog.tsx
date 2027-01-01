import { useEffect, useState, type FormEvent } from "react";

import { trackersApi, type CellValue, type TrackerColumn, type TrackerRowData } from "../../api/trackers";
import { fieldErrorsFrom } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Input, Select } from "../ui/Field";
import { Modal } from "../ui/Modal";

interface Props {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
  trackerId: number;
  columns: TrackerColumn[];
  row: TrackerRowData | null; // null means a new row
}

function initial(columns: TrackerColumn[], row: TrackerRowData | null): Record<string, string | boolean> {
  const out: Record<string, string | boolean> = {};
  for (const c of columns) {
    const v = row?.values[c.key];
    if (c.type === "checkbox") out[c.key] = v === true;
    else out[c.key] = v === null || v === undefined ? "" : String(v);
  }
  return out;
}

export function RowDialog({ open, onClose, onSaved, trackerId, columns, row }: Props) {
  const [form, setForm] = useState<Record<string, string | boolean>>(() => initial(columns, row));
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setForm(initial(columns, row));
      setError(null);
      setFieldErrors({});
    }
  }, [open, columns, row]);

  function set(key: string, value: string | boolean) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const values: Record<string, CellValue> = {};
    for (const c of columns) {
      const raw = form[c.key];
      if (c.type === "checkbox") values[c.key] = raw === true;
      else values[c.key] = typeof raw === "string" && raw.trim() !== "" ? raw.trim() : null;
    }
    setSaving(true);
    setError(null);
    setFieldErrors({});
    try {
      if (row) await trackersApi.updateRow(trackerId, row.id, values);
      else await trackersApi.addRow(trackerId, values);
      onSaved();
      onClose();
    } catch (err) {
      const mapped = fieldErrorsFrom(err, Object.fromEntries(columns.map((c) => [c.key, c.key])));
      setError(mapped.form ?? "Check the highlighted values.");
      setFieldErrors(Object.fromEntries(Object.entries(mapped).filter(([k]) => k !== "form")) as Record<string, string>);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={row ? "Edit row" : "Add row"}
      description="Blank cells are kept empty. Dates use YYYY-MM-DD."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="row-form" loading={saving}>{row ? "Save row" : "Add row"}</Button>
        </>
      }
    >
      <form id="row-form" onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
        {error && (
          <div className="sm:col-span-2">
            <Alert tone="danger" title="Could not save the row">{error}</Alert>
          </div>
        )}
        {columns.map((c) => {
          const err = fieldErrors[c.key];
          const label = c.required ? `${c.label} *` : c.label;
          if (c.type === "checkbox") {
            return (
              <label key={c.key} className="flex items-center gap-2 self-end text-sm text-slate-700 dark:text-slate-200">
                <input type="checkbox" checked={form[c.key] === true} onChange={(e) => set(c.key, e.target.checked)} />
                {c.label}
              </label>
            );
          }
          if (c.type === "select") {
            return (
              <Select key={c.key} label={label} name={c.key} value={String(form[c.key] ?? "")} onChange={(e) => set(c.key, e.target.value)} error={err}>
                <option value="">—</option>
                {c.options.map((o) => <option key={o} value={o}>{o}</option>)}
              </Select>
            );
          }
          const inputType = c.type === "number" ? "text" : c.type === "date" ? "date" : "text";
          return (
            <Input
              key={c.key}
              label={label}
              name={c.key}
              type={inputType}
              inputMode={c.type === "number" ? "decimal" : undefined}
              value={String(form[c.key] ?? "")}
              onChange={(e) => set(c.key, e.target.value)}
              error={err}
              maxLength={c.type === "text" ? 2000 : 40}
            />
          );
        })}
      </form>
    </Modal>
  );
}
