import { useEffect, useState, type FormEvent } from "react";

import { researchApi, type ResearchCatalogue, type ResearchCategory, type ResearchDepth, type ResearchFormat, type ResearchReport } from "../../api/research";
import { describeError } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Input, Select, Textarea } from "../ui/Field";
import { Modal } from "../ui/Modal";
import { LoadingState } from "../ui/Spinner";

interface Props {
  open: boolean;
  onClose: () => void;
  onCreated: (report: ResearchReport) => void;
}

export function NewResearchDialog({ open, onClose, onCreated }: Props) {
  const [catalogue, setCatalogue] = useState<ResearchCatalogue | null>(null);
  const [query, setQuery] = useState("");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<ResearchCategory>("market");
  const [depth, setDepth] = useState<ResearchDepth>("standard");
  const [sourceCount, setSourceCount] = useState(5);
  const [format, setFormat] = useState<ResearchFormat>("report");
  const [error, setError] = useState<string | null>(null);
  const [queryError, setQueryError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || catalogue) return;
    researchApi.catalogue().then(setCatalogue).catch((err) => setError(describeError(err)));
  }, [open, catalogue]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) {
      setQueryError("Enter the research question.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const report = await researchApi.create({ title: title.trim(), query: query.trim(), category, depth, source_count: sourceCount, report_format: format });
      onCreated(report);
      setQuery("");
      setTitle("");
      onClose();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="New research report"
      description="Write the question and choose how deep to go. Live search needs a provider; without one, you can write the report and add sources yourself."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="new-research-form" loading={saving} disabled={!catalogue}>Create report</Button>
        </>
      }
    >
      {!catalogue ? (
        <LoadingState label="Loading options…" />
      ) : (
        <form id="new-research-form" onSubmit={submit} className="flex flex-col gap-4" noValidate>
          {error && <Alert tone="danger" title="Could not create the report">{error}</Alert>}
          <Textarea label="Research question" name="query" value={query} onChange={(e) => { setQuery(e.target.value); setQueryError(null); }} rows={3} maxLength={500} required error={queryError} />
          <Input label="Title (optional)" name="title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} hint="Leave blank to use the question." />
          <div className="grid gap-4 sm:grid-cols-2">
            <Select label="Category" name="category" value={category} onChange={(e) => setCategory(e.target.value as ResearchCategory)}>
              {catalogue.categories.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
            </Select>
            <Select label="Depth" name="depth" value={depth} onChange={(e) => setDepth(e.target.value as ResearchDepth)}>
              {catalogue.depths.map((d) => <option key={d} value={d}>{d.charAt(0).toUpperCase() + d.slice(1)}</option>)}
            </Select>
            <Input label="Number of sources" name="source_count" type="number" min={1} max={50} value={sourceCount} onChange={(e) => setSourceCount(Number(e.target.value))} />
            <Select label="Format" name="report_format" value={format} onChange={(e) => setFormat(e.target.value as ResearchFormat)}>
              {catalogue.formats.map((f) => <option key={f} value={f}>{f.charAt(0).toUpperCase() + f.slice(1)}</option>)}
            </Select>
          </div>
        </form>
      )}
    </Modal>
  );
}
