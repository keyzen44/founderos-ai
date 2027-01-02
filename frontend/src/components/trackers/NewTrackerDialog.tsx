import { useEffect, useState, type FormEvent } from "react";

import { trackersApi, type TemplateInfo, type TrackerSummaryInfo, type UploadPreview } from "../../api/trackers";
import { describeError } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Input, Select } from "../ui/Field";
import { Modal } from "../ui/Modal";
import { LoadingState } from "../ui/Spinner";

interface Props {
  open: boolean;
  onClose: () => void;
  onCreated: (tracker: TrackerSummaryInfo) => void;
}

const MAX_BYTES = 10 * 1024 * 1024;

export function NewTrackerDialog({ open, onClose, onCreated }: Props) {
  const [mode, setMode] = useState<"template" | "upload">("template");
  const [templates, setTemplates] = useState<TemplateInfo[] | null>(null);
  const [templateKey, setTemplateKey] = useState("investor_pipeline");
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<UploadPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [nameError, setNameError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || templates) return;
    trackersApi.templates().then(setTemplates).catch((err) => setError(describeError(err)));
  }, [open, templates]);

  async function chooseFile(f: File | null) {
    setFile(f);
    setPreview(null);
    setError(null);
    if (!f) return;
    if (f.size > MAX_BYTES) {
      setError("The file is larger than 10 MB.");
      return;
    }
    try {
      setPreview(await trackersApi.preview(f));
    } catch (err) {
      setError(describeError(err));
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setNameError("Give the tracker a name.");
      return;
    }
    if (mode === "upload" && !file) {
      setError("Choose a CSV or Excel file to import.");
      return;
    }
    if (mode === "upload" && !preview) return; // the preview error, if any, is already shown above
    setSaving(true);
    setError(null);
    try {
      const tracker =
        mode === "template"
          ? await trackersApi.create(name.trim(), templateKey)
          : await trackersApi.importFile(file as File, name.trim());
      onCreated(tracker);
      reset();
      onClose();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setSaving(false);
    }
  }

  function reset() {
    setName("");
    setNameError(null);
    setFile(null);
    setPreview(null);
    setMode("template");
  }

  return (
    <Modal
      open={open}
      onClose={() => { reset(); onClose(); }}
      title="New tracker"
      description="Start from one of eight templates, or import a CSV or Excel file."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={() => { reset(); onClose(); }}>Cancel</Button>
          <Button type="submit" form="new-tracker-form" loading={saving}>Create tracker</Button>
        </>
      }
    >
      <form id="new-tracker-form" onSubmit={submit} className="flex flex-col gap-4" noValidate>
        {error && <Alert tone="danger" title="Could not create the tracker">{error}</Alert>}
        <div role="radiogroup" aria-label="Start from" className="flex gap-2">
          {(["template", "upload"] as const).map((m) => (
            <button
              key={m}
              type="button"
              role="radio"
              aria-checked={mode === m}
              onClick={() => setMode(m)}
              className={`rounded-lg border px-3 py-1.5 text-sm ${mode === m ? "border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-300" : "border-slate-300 text-slate-700 dark:border-slate-700 dark:text-slate-200"}`}
            >
              {m === "template" ? "From a template" : "Import CSV or Excel"}
            </button>
          ))}
        </div>

        <Input label="Tracker name" name="name" value={name} onChange={(e) => { setName(e.target.value); setNameError(null); }} maxLength={120} required error={nameError} />

        {mode === "template" ? (
          !templates ? (
            <LoadingState label="Loading templates…" />
          ) : (
            <Select label="Template" name="template" value={templateKey} onChange={(e) => setTemplateKey(e.target.value)} hint={templates.find((t) => t.key === templateKey)?.columns.map((c) => c.label).join(" · ")}>
              {templates.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
            </Select>
          )
        ) : (
          <div className="flex flex-col gap-3">
            <div className="flex flex-col gap-1.5">
              <label htmlFor="tracker-file" className="text-sm font-medium text-slate-700 dark:text-slate-200">File (.csv or .xlsx, 10 MB, 5,000 rows)</label>
              <input
                id="tracker-file"
                name="file"
                type="file"
                accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                onChange={(e) => chooseFile(e.target.files?.[0] ?? null)}
                className="text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 dark:text-slate-200 dark:file:bg-slate-800"
              />
            </div>
            {preview && (
              <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700">
                <p className="px-3 pt-3 text-sm text-slate-700 dark:text-slate-200">
                  Preview: {preview.row_count} row{preview.row_count === 1 ? "" : "s"}, {preview.columns.length} column{preview.columns.length === 1 ? "" : "s"}
                </p>
                <table className="mt-2 min-w-full text-left text-xs">
                  <thead>
                    <tr>{preview.columns.map((c) => <th key={c.key} className="px-3 py-2 font-medium text-slate-600 dark:text-slate-300">{c.label} <span className="text-slate-400">({c.type})</span></th>)}</tr>
                  </thead>
                  <tbody>
                    {preview.sample.map((r, i) => (
                      <tr key={i} className="border-t border-slate-100 dark:border-slate-800">
                        {r.map((cell, j) => <td key={j} className="px-3 py-1.5 text-slate-700 dark:text-slate-300">{cell}</td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </form>
    </Modal>
  );
}
