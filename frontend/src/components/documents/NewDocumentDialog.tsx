import { useState, type FormEvent } from "react";

import { documentsApi, DOCUMENT_TYPE_LABELS, type DocumentType, type DocumentVisibility } from "../../api/documents";
import { describeError } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Input, Select } from "../ui/Field";
import { Modal } from "../ui/Modal";

interface Props {
  open: boolean;
  onClose: () => void;
  onCreated: (id: number) => void;
}

export function NewDocumentDialog({ open, onClose, onCreated }: Props) {
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState<DocumentType>("memo");
  const [visibility, setVisibility] = useState<DocumentVisibility>("private");
  const [useTemplate, setUseTemplate] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [titleError, setTitleError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim()) {
      setTitleError("Give the document a title.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const doc = await documentsApi.create({ title: title.trim(), doc_type: docType, visibility, use_template: useTemplate });
      onCreated(doc.id);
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
      title="New document"
      description="Start from a template for this document type, or from a blank page."
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="new-document-form" loading={saving}>Create document</Button>
        </>
      }
    >
      <form id="new-document-form" onSubmit={submit} className="flex flex-col gap-4" noValidate>
        {error && <Alert tone="danger" title="Could not create the document">{error}</Alert>}
        <Input label="Title" name="title" value={title} onChange={(e) => { setTitle(e.target.value); setTitleError(null); }} maxLength={200} required error={titleError} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Select label="Document type" name="doc_type" value={docType} onChange={(e) => setDocType(e.target.value as DocumentType)}>
            {(Object.keys(DOCUMENT_TYPE_LABELS) as DocumentType[]).map((t) => <option key={t} value={t}>{DOCUMENT_TYPE_LABELS[t]}</option>)}
          </Select>
          <Select label="Visibility" name="visibility" value={visibility} onChange={(e) => setVisibility(e.target.value as DocumentVisibility)} hint="Team members can read team documents only.">
            <option value="private">Private (only me and the founder)</option>
            <option value="team">Team (can be read by the team)</option>
          </Select>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-200">
          <input type="checkbox" checked={useTemplate} onChange={(e) => setUseTemplate(e.target.checked)} />
          Start from the {DOCUMENT_TYPE_LABELS[docType].toLowerCase()} template
        </label>
      </form>
    </Modal>
  );
}
