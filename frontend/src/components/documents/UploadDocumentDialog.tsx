import { useState, type FormEvent } from "react";

import { documentsApi, type DocumentVisibility } from "../../api/documents";
import { describeError } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Select } from "../ui/Field";
import { Modal } from "../ui/Modal";

const MAX_BYTES = 10 * 1024 * 1024;

interface Props {
  open: boolean;
  onClose: () => void;
  onUploaded: (id: number) => void;
}

export function UploadDocumentDialog({ open, onClose, onUploaded }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [visibility, setVisibility] = useState<DocumentVisibility>("private");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    if (file.size > MAX_BYTES) {
      setError("The file is larger than 10 MB.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const doc = await documentsApi.upload(file, visibility);
      onUploaded(doc.id);
      setFile(null);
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
      title="Upload a document"
      description="Upload a .docx or .txt file (10 MB maximum). The original file is kept exactly as uploaded, and an editable copy is created."
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="upload-document-form" loading={saving} disabled={!file}>Upload</Button>
        </>
      }
    >
      <form id="upload-document-form" onSubmit={submit} className="flex flex-col gap-4" noValidate>
        {error && <Alert tone="danger" title="Could not upload">{error}</Alert>}
        <div className="flex flex-col gap-1.5">
          <label htmlFor="upload-file" className="text-sm font-medium text-slate-700 dark:text-slate-200">File</label>
          <input
            id="upload-file"
            name="file"
            type="file"
            accept=".docx,.txt,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 dark:text-slate-200 dark:file:bg-slate-800"
          />
        </div>
        <Select label="Visibility" name="visibility" value={visibility} onChange={(e) => setVisibility(e.target.value as DocumentVisibility)}>
          <option value="private">Private</option>
          <option value="team">Team</option>
        </Select>
      </form>
    </Modal>
  );
}
