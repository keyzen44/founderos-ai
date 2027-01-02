import { useEffect, useState } from "react";

import {
  documentsApi,
  DOCUMENT_TYPE_LABELS,
  type DocumentDetail,
  type DocumentSummary,
  type DocumentType,
  type DocumentVisibility,
} from "../../api/documents";
import { NewDocumentDialog } from "../../components/documents/NewDocumentDialog";
import { UploadDocumentDialog } from "../../components/documents/UploadDocumentDialog";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button, buttonClasses } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Input, Select, Textarea } from "../../components/ui/Field";
import { DocumentAssistCard } from "../../components/documents/DocumentAssistCard";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useToast } from "../../components/ui/Toast";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";

export default function DocumentsPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("documents:manage");
  const { notify } = useToast();

  const [q, setQ] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [docType, setDocType] = useState("");
  const [docs, setDocs] = useState<DocumentSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedQ(q), 250);
    return () => window.clearTimeout(t);
  }, [q]);

  useEffect(() => {
    let active = true;
    setError(null);
    documentsApi
      .list({ q: debouncedQ || undefined, doc_type: docType || undefined })
      .then((items) => active && setDocs(items))
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [debouncedQ, docType, reloadKey]);

  const refresh = () => setReloadKey((k) => k + 1);

  return (
    <>
      <PageHeader
        eyebrow="Document Studio"
        title="Documents"
        description="Write business documents from templates, keep every saved version, and download DOCX or PDF."
        actions={
          canManage ? (
            <>
              <Button variant="secondary" onClick={() => setUploading(true)}>Upload</Button>
              <Button onClick={() => setCreating(true)}>New document</Button>
            </>
          ) : undefined
        }
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)]">
        <Card bodyClassName="p-0">
          <div className="flex flex-col gap-3 border-b border-slate-200 p-4 dark:border-slate-800">
            <Input label="Search titles" name="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} maxLength={120} placeholder={canManage ? "Title or content" : "Title"} />
            <Select label="Type" name="doc_type" value={docType} onChange={(e) => setDocType(e.target.value)}>
              <option value="">All types</option>
              {(Object.keys(DOCUMENT_TYPE_LABELS) as DocumentType[]).map((t) => <option key={t} value={t}>{DOCUMENT_TYPE_LABELS[t]}</option>)}
            </Select>
          </div>
          {error ? (
            <div className="p-4"><ErrorState title="Could not load documents" message={error} onRetry={refresh} /></div>
          ) : docs === null ? (
            <div className="p-4"><LoadingState label="Loading documents…" /></div>
          ) : docs.length === 0 ? (
            <div className="p-4">
              <EmptyState icon="document" title="No documents found" description={q || docType ? "Nothing matches these filters." : "Create a document from a template or upload one."} />
            </div>
          ) : (
            <ul aria-label="Documents" className="divide-y divide-slate-100 dark:divide-slate-800">
              {docs.map((d) => (
                <li key={d.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(d.id)}
                    aria-current={d.id === selectedId ? "true" : undefined}
                    className={`flex w-full flex-col gap-1 px-4 py-3 text-left transition-colors hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none dark:hover:bg-slate-800/60 ${d.id === selectedId ? "bg-slate-50 dark:bg-slate-800/60" : ""}`}
                  >
                    <span className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{d.title}</span>
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      {DOCUMENT_TYPE_LABELS[d.doc_type]} · {d.visibility === "team" ? "Team" : "Private"}
                      {d.has_original ? " · Uploaded original" : ""}
                      {d.released_at ? " · Released" : ""}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {selectedId !== null ? (
          <DocumentEditor
            key={selectedId}
            id={selectedId}
            canManage={canManage}
            onChanged={refresh}
            onDeleted={() => {
              setSelectedId(null);
              refresh();
              notify({ tone: "success", title: "Document deleted" });
            }}
            notify={notify}
          />
        ) : (
          <Card>
            <EmptyState icon="document" title="Select a document" description="Choose a document on the left to edit, export or review its history." />
          </Card>
        )}
      </div>

      <NewDocumentDialog
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(id) => {
          setSelectedId(id);
          refresh();
          notify({ tone: "success", title: "Document created" });
        }}
      />
      <UploadDocumentDialog
        open={uploading}
        onClose={() => setUploading(false)}
        onUploaded={(id) => {
          setSelectedId(id);
          refresh();
          notify({ tone: "success", title: "Uploaded", message: "The original file is kept unchanged." });
        }}
      />
    </>
  );
}

function DocumentEditor({
  id,
  canManage,
  onChanged,
  onDeleted,
  notify,
}: {
  id: number;
  canManage: boolean;
  onChanged: () => void;
  onDeleted: () => void;
  notify: ReturnType<typeof useToast>["notify"];
}) {
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [visibility, setVisibility] = useState<DocumentVisibility>("private");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [restoring, setRestoring] = useState<number | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    let active = true;
    setLoadError(null);
    documentsApi
      .get(id)
      .then((d) => {
        if (!active) return;
        setDoc(d);
        setTitle(d.title);
        setContent(d.content);
        setVisibility(d.visibility);
      })
      .catch((err) => active && setLoadError(describeError(err)));
    return () => {
      active = false;
    };
  }, [id]);

  if (loadError) return <Card><ErrorState title="Could not open this document" message={loadError} /></Card>;
  if (!doc) return <Card><LoadingState label="Opening document…" /></Card>;

  const dirty = title !== doc.title || content !== doc.content || visibility !== doc.visibility;

  function applyDoc(d: DocumentDetail) {
    setDoc(d);
    setTitle(d.title);
    setContent(d.content);
    setVisibility(d.visibility);
    setNote("");
    onChanged();
  }

  async function save() {
    setSaving(true);
    setError(null);
    try {
      applyDoc(await documentsApi.update(id, { title, content, visibility, note: note.trim() }));
      notify({ tone: "success", title: "Saved", message: "A version was added to the history." });
    } catch (err) {
      setError(describeError(err));
    } finally {
      setSaving(false);
    }
  }

  async function restore(versionNo: number) {
    setRestoring(null);
    setError(null);
    try {
      applyDoc(await documentsApi.restore(id, versionNo));
      notify({ tone: "success", title: `Restored version ${versionNo}` });
    } catch (err) {
      setError(describeError(err));
    }
  }

  async function remove() {
    try {
      await documentsApi.remove(id);
      onDeleted();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <Card
      title={doc.title}
      description={`${DOCUMENT_TYPE_LABELS[doc.doc_type]}${doc.author ? ` · by ${doc.author.full_name}` : ""}`}
      actions={
        <div className="flex flex-wrap justify-end gap-2">
          {doc.released_at && <Badge tone="success">Released {new Date(doc.released_at).toLocaleDateString()}</Badge>}
          <Badge tone={doc.visibility === "team" ? "indigo" : "neutral"}>{doc.visibility === "team" ? "Team" : "Private"}</Badge>
        </div>
      }
    >
      <div className="flex flex-col gap-4">
        {error && <Alert tone="danger" title="Something went wrong">{error}</Alert>}

        {doc.has_original && (
          <Alert tone="info" title="Uploaded original kept">
            <span>
              {doc.original_filename} · SHA-256 {doc.original_sha256.slice(0, 16)}…{" "}
              <a className="underline" href={documentsApi.originalUrl(id)} download>Download original</a>
            </span>
          </Alert>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <Input label="Title" name="title" value={title} onChange={(e) => setTitle(e.target.value)} disabled={!canManage} maxLength={200} />
          <Select label="Visibility" name="visibility" value={visibility} onChange={(e) => setVisibility(e.target.value as DocumentVisibility)} disabled={!canManage}>
            <option value="private">Private</option>
            <option value="team">Team</option>
          </Select>
        </div>

        <Textarea
          label="Content"
          name="content"
          value={content}
          onChange={(e) => setContent(e.target.value)}
          rows={16}
          maxLength={200000}
          disabled={!canManage}
          hint="Use # for headings, - for bullet points, and a blank line between paragraphs."
          className="font-mono text-[13px]"
        />

        {canManage && <DocumentAssistCard docId={id} dirty={dirty} onUse={(text) => setContent(text)} />}

        {canManage && (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex-1">
              <Input label="Change note" name="note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={200} placeholder="Optional, e.g. Added budget" />
            </div>
            <Button onClick={save} loading={saving} disabled={!dirty}>Save version</Button>
            <Button variant="ghost" onClick={() => { setTitle(doc.title); setContent(doc.content); setVisibility(doc.visibility); }} disabled={!dirty}>Discard</Button>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2 border-t border-slate-200 pt-4 dark:border-slate-800">
          <span className="mr-2 text-sm font-medium text-slate-700 dark:text-slate-200">Export</span>
          <a className={buttonClasses({ variant: "secondary", size: "sm" })} href={documentsApi.exportUrl(id, "docx")} download>Download DOCX</a>
          <a className={buttonClasses({ variant: "secondary", size: "sm" })} href={documentsApi.exportUrl(id, "pdf")} download>Download PDF</a>
          {canManage && (
            <Button variant="danger" size="sm" className="ml-auto" onClick={() => setDeleting(true)}>Delete</Button>
          )}
        </div>

        <div>
          <p className="mb-2 text-sm font-medium text-slate-700 dark:text-slate-200">Version history</p>
          {doc.versions.length === 0 ? (
            <p className="text-xs text-slate-500 dark:text-slate-400">No versions yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
              {doc.versions.slice().reverse().map((v) => (
                <li key={v.version_no} className="flex items-center justify-between gap-3 py-2">
                  <span className="min-w-0 text-slate-600 dark:text-slate-300">
                    <span className="font-medium">v{v.version_no}</span> · {v.note || "Saved"}
                    {v.created_at ? <span className="text-xs text-slate-500"> · {new Date(v.created_at).toLocaleString()}</span> : null}
                  </span>
                  {canManage && v.version_no !== doc.versions.length && (
                    <Button variant="ghost" size="sm" onClick={() => setRestoring(v.version_no)}>Restore</Button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={restoring !== null}
        title="Restore this version?"
        message="The current content is kept in the history, so you can switch back."
        confirmLabel="Restore"
        onConfirm={() => restoring !== null && restore(restoring)}
        onCancel={() => setRestoring(null)}
      />
      <ConfirmDialog
        open={deleting}
        title="Delete this document?"
        message="It will be removed from the list. Its history is kept for the record."
        confirmLabel="Delete"
        tone="danger"
        onConfirm={remove}
        onCancel={() => setDeleting(false)}
      />
    </Card>
  );
}
