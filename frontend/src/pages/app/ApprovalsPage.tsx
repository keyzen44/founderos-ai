import { useCallback, useEffect, useState, type FormEvent } from "react";

import { approvalsApi, type Approval, type ApprovalEvent, type ApprovalStatus } from "../../api/approvals";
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
  const [errors, setErrors] = useState<FieldErrors>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    approvalsApi.types().then(setTypes).catch(() => setErrors({ form: "Could not load approval types." }));
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErrors({});
    setSaving(true);
    try {
      onCreated(await approvalsApi.submit({ approval_type: type, title: title.trim(), summary: summary.trim() }));
    } catch (err) {
      setErrors(fieldErrorsFrom(err, { title: "title", approval_type: "type", summary: "summary" }));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open
      onClose={onClose}
      title="Request approval"
      description="Describe what needs a decision. Nothing changes until it is approved."
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="new-approval-form" loading={saving} disabled={!title.trim()}>Send request</Button>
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
      </form>
    </Modal>
  );
}
