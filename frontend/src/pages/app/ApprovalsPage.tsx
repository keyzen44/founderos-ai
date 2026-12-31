import { useCallback, useEffect, useState, type FormEvent } from "react";

import { approvalsApi, type Approval, type ApprovalEvent, type ApprovalStatus } from "../../api/approvals";
import { documentsApi, type DocumentSummary } from "../../api/documents";
import { meetingsApi, type Meeting } from "../../api/meetings";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Input, Select, Textarea } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useToast } from "../../components/ui/Toast";
import { useAuth } from "../../lib/AuthContext";
import { cn } from "../../lib/cn";
import { describeError, fieldErrorsFrom, type FieldErrors } from "../../lib/formErrors";

const STATUS_TONE: Record<ApprovalStatus, BadgeTone> = { pending: "warning", approved: "success", rejected: "danger" };
const FILTERS: { value: ApprovalStatus | "all"; label: string }[] = [
  { value: "all", label: "All" },
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
];

export default function ApprovalsPage() {
  const { user, hasPermission } = useAuth();
  const { notify } = useToast();
  const canSubmit = hasPermission("approvals:submit");
  const canDecide = hasPermission("approvals:decide");

  const [filter, setFilter] = useState<ApprovalStatus | "all">("all");
  const [items, setItems] = useState<Approval[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setError(null);
    approvalsApi
      .list(filter === "all" ? undefined : filter)
      .then((list) => active && setItems(list))
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [filter, reloadKey]);

  const refresh = () => setReloadKey((k) => k + 1);

  return (
    <div>
      <PageHeader
        eyebrow="Approvals"
        title="Approval centre"
        description="Sensitive changes, communications, stakeholder requests, AI actions and documents wait here for a decision."
        actions={canSubmit ? <Button onClick={() => setCreating(true)}>Request approval</Button> : undefined}
      />
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <Card title="Requests" description={canDecide ? "All requests from your team." : "Requests you submitted."}>
          <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label="Filter by status">
            {FILTERS.map((f) => (
              <Button key={f.value} size="sm" variant={filter === f.value ? "primary" : "secondary"} aria-pressed={filter === f.value} onClick={() => setFilter(f.value)}>
                {f.label}
              </Button>
            ))}
          </div>
          {error && <ErrorState message={error} onRetry={refresh} />}
          {!error && items === null && <LoadingState label="Loading approvals" />}
          {items !== null && items.length === 0 && (
            <EmptyState icon="approvals" title="No requests here" description={canSubmit ? "Request an approval when a change needs a decision." : "Nothing is waiting for you."} />
          )}
          {items !== null && items.length > 0 && (
            <ul className="flex flex-col divide-y divide-slate-100 dark:divide-slate-800">
              {items.map((a) => (
                <li key={a.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(a.id)}
                    aria-current={a.id === selectedId ? "true" : undefined}
                    className={cn("flex w-full flex-col gap-1 px-2 py-3 text-left hover:bg-slate-50 dark:hover:bg-slate-800/60", a.id === selectedId && "bg-slate-50 dark:bg-slate-800/60")}
                  >
                    <span className="flex items-center gap-2">
                      <span className="text-sm font-medium text-slate-900 dark:text-slate-100">{a.title}</span>
                      <Badge tone={STATUS_TONE[a.status]}>{a.status}</Badge>
                    </span>
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      {a.type_label}
                      {a.requester ? ` · from ${a.requester}` : ""}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {selectedId !== null ? (
          <ApprovalDetail key={selectedId} id={selectedId} currentUserName={user?.full_name ?? null} canDecide={canDecide} onChanged={refresh} />
        ) : (
          <Card title="Details">
            <EmptyState icon="approvals" title="Select a request" description="Open a request to read it, decide on it, or add a comment." />
          </Card>
        )}
      </div>

      {creating && <NewApprovalDialog onClose={() => setCreating(false)} onCreated={(a) => { setCreating(false); setSelectedId(a.id); refresh(); notify({ tone: "success", title: "Approval requested", message: "The founder will be asked to decide." }); }} />}
    </div>
  );
}

function ApprovalDetail({ id, currentUserName, canDecide, onChanged }: { id: number; currentUserName: string | null; canDecide: boolean; onChanged: () => void }) {
  const { notify } = useToast();
  const [approval, setApproval] = useState<Approval | null>(null);
  const [history, setHistory] = useState<ApprovalEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [decisionNote, setDecisionNote] = useState("");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    Promise.all([approvalsApi.get(id), approvalsApi.history(id)])
      .then(([a, h]) => {
        setApproval(a);
        setHistory(h);
      })
      .catch((err) => setError(describeError(err)));
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <Card title="Details"><ErrorState message={error} onRetry={load} /></Card>;
  if (!approval) return <Card title="Details"><LoadingState label="Loading request" /></Card>;

  const isOwn = currentUserName !== null && approval.requester === currentUserName;
  const canAct = canDecide && approval.status === "pending" && !isOwn;

  const decide = async (decision: "approved" | "rejected") => {
    setBusy(decision);
    try {
      await approvalsApi.decide(id, decision, decisionNote.trim());
      setDecisionNote("");
      notify({ tone: "success", title: decision === "approved" ? "Approved" : "Rejected" });
      load();
      onChanged();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(null);
    }
  };

  const addComment = async (e: FormEvent) => {
    e.preventDefault();
    if (!comment.trim()) return;
    setBusy("comment");
    try {
      await approvalsApi.comment(id, comment.trim());
      setComment("");
      load();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card
      title={approval.title}
      description={`${approval.type_label} · requested ${approval.requested_at ? new Date(approval.requested_at).toLocaleString() : ""}`}
      actions={<Badge tone={STATUS_TONE[approval.status]}>{approval.status}</Badge>}
    >
      <div className="flex flex-col gap-5 text-sm">
        <dl className="grid grid-cols-2 gap-3">
          <div><dt className="text-slate-500">Requested by</dt><dd className="font-medium text-slate-800 dark:text-slate-100">{approval.requester ?? "Unknown"}</dd></div>
          <div><dt className="text-slate-500">Decided by</dt><dd className="font-medium text-slate-800 dark:text-slate-100">{approval.approver ?? "Not yet"}</dd></div>
          <div><dt className="text-slate-500">Decided at</dt><dd className="font-medium text-slate-800 dark:text-slate-100">{approval.decided_at ? new Date(approval.decided_at).toLocaleString() : "Not yet"}</dd></div>
          <div><dt className="text-slate-500">Decision note</dt><dd className="font-medium text-slate-800 dark:text-slate-100">{approval.decision_comment ?? "None"}</dd></div>
        </dl>
        {approval.summary && <p className="whitespace-pre-wrap rounded-md bg-slate-50 p-3 text-slate-700 dark:bg-slate-900 dark:text-slate-200">{approval.summary}</p>}

        {canAct && (
          <div className="flex flex-col gap-3 border-t border-slate-200 pt-4 dark:border-slate-700">
            <Textarea label="Decision note (optional)" name="decision_note" rows={2} maxLength={2000} value={decisionNote} onChange={(e) => setDecisionNote(e.target.value)} />
            <div className="flex gap-2">
              <Button onClick={() => void decide("approved")} loading={busy === "approved"} disabled={busy !== null}>Approve</Button>
              <Button variant="danger" onClick={() => void decide("rejected")} loading={busy === "rejected"} disabled={busy !== null}>Reject</Button>
            </div>
          </div>
        )}
        {approval.status === "pending" && isOwn && (
          <Alert tone="info">You submitted this request, so another approver has to decide on it.</Alert>
        )}

        <div className="flex flex-col gap-3 border-t border-slate-200 pt-4 dark:border-slate-700">
          <p className="font-medium text-slate-800 dark:text-slate-100">History</p>
          <ol className="flex flex-col gap-2">
            {history.map((e) => (
              <li key={e.id} className="rounded-md border border-slate-200 p-2 dark:border-slate-700">
                <span className="text-xs text-slate-500">
                  {e.created_at ? new Date(e.created_at).toLocaleString() : ""} · {e.actor ?? "System"} · {e.kind}
                </span>
                {e.body && <p className="mt-1 whitespace-pre-wrap text-slate-700 dark:text-slate-200">{e.body}</p>}
              </li>
            ))}
          </ol>
          <form onSubmit={addComment} className="flex flex-col gap-2">
            <Textarea label="Add a comment" name="comment" rows={2} maxLength={2000} value={comment} onChange={(e) => setComment(e.target.value)} />
            <div>
              <Button type="submit" size="sm" variant="secondary" loading={busy === "comment"} disabled={!comment.trim()}>Add comment</Button>
            </div>
          </form>
        </div>
      </div>
    </Card>
  );
}

function NewApprovalDialog({ onClose, onCreated }: { onClose: () => void; onCreated: (a: Approval) => void }) {
  const [types, setTypes] = useState<{ value: string; label: string }[]>([]);
  const [type, setType] = useState("communication");
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [meetings, setMeetings] = useState<Meeting[] | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[] | null>(null);
  const [meetingId, setMeetingId] = useState("");
  const [documentId, setDocumentId] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newStart, setNewStart] = useState("");
  const [newLocation, setNewLocation] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    approvalsApi.types().then(setTypes).catch(() => setErrors({ form: "Could not load approval types." }));
    meetingsApi.list({}).then((r) => setMeetings(r.items.filter((m) => m.status !== "cancelled"))).catch(() => setMeetings([]));
    documentsApi.list({}).then(setDocuments).catch(() => setDocuments([]));
  }, []);

  const needsMeeting = type === "meeting_change";
  const needsDocument = type === "document";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErrors({});
    const input: Parameters<typeof approvalsApi.submit>[0] = { approval_type: type, title: title.trim(), summary: summary.trim() };
    if (needsMeeting) {
      if (!meetingId) return setErrors({ target: "Choose the meeting this change is for." });
      const changes: Record<string, string> = {};
      if (newTitle.trim()) changes.title = newTitle.trim();
      if (newStart) changes.starts_at = newStart;
      if (newLocation.trim()) changes.location = newLocation.trim();
      if (Object.keys(changes).length === 0) return setErrors({ changes: "Enter at least one change: a new title, time or location." });
      Object.assign(input, { target_type: "meeting", target_id: Number(meetingId), changes });
    }
    if (needsDocument) {
      if (!documentId) return setErrors({ target: "Choose the document to release." });
      Object.assign(input, { target_type: "document", target_id: Number(documentId) });
    }
    setSaving(true);
    try {
      onCreated(await approvalsApi.submit(input));
    } catch (err) {
      setErrors(fieldErrorsFrom(err, { title: "title", approval_type: "type", summary: "summary", target_id: "target", target_type: "target", changes: "changes", starts_at: "changes" }));
    } finally {
      setSaving(false);
    }
  };

  const targetReady = needsMeeting ? meetingId !== "" && (newTitle.trim() !== "" || newStart !== "" || newLocation.trim() !== "") : needsDocument ? documentId !== "" : true;

  return (
    <Modal
      open
      onClose={onClose}
      title="Request approval"
      description="Describe what needs a decision. Nothing changes until it is approved."
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="new-approval-form" loading={saving} disabled={!title.trim() || !targetReady}>Send request</Button>
        </>
      }
    >
      <form id="new-approval-form" onSubmit={submit} className="flex flex-col gap-4" noValidate>
        {errors.form && <Alert tone="danger">{errors.form}</Alert>}
        <Select label="Type" name="approval_type" value={type} onChange={(e) => setType(e.target.value)} error={errors.type}>
          {types.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
        </Select>
        <Input label="Title" name="title" value={title} onChange={(e) => setTitle(e.target.value)} error={errors.title} maxLength={200} />
        <Textarea label="Details" name="summary" value={summary} onChange={(e) => setSummary(e.target.value)} error={errors.summary} rows={4} maxLength={4000} />

        {needsMeeting && (
          <fieldset className="flex flex-col gap-3 rounded-md border border-slate-200 p-3 dark:border-slate-700">
            <legend className="px-1 text-sm font-medium text-slate-800 dark:text-slate-100">Meeting change</legend>
            <Select label="Meeting" name="target_meeting" value={meetingId} onChange={(e) => setMeetingId(e.target.value)} error={errors.target}>
              <option value="">{meetings === null ? "Loading meetings…" : "Choose a meeting"}</option>
              {(meetings ?? []).map((m) => <option key={m.id} value={m.id}>{m.title}</option>)}
            </Select>
            <p className="text-xs text-slate-500 dark:text-slate-400">Fill in only what should change. Approving applies these values to the meeting.</p>
            <Input label="New title" name="new_title" value={newTitle} onChange={(e) => setNewTitle(e.target.value)} maxLength={200} />
            <Input label="New start" name="new_start" type="datetime-local" value={newStart} onChange={(e) => setNewStart(e.target.value)} error={errors.changes} />
            <Input label="New location" name="new_location" value={newLocation} onChange={(e) => setNewLocation(e.target.value)} maxLength={200} />
          </fieldset>
        )}

        {needsDocument && (
          <Select label="Document to release" name="target_document" value={documentId} onChange={(e) => setDocumentId(e.target.value)} error={errors.target}>
            <option value="">{documents === null ? "Loading documents…" : "Choose a document"}</option>
            {(documents ?? []).map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
          </Select>
        )}
      </form>
    </Modal>
  );
}
