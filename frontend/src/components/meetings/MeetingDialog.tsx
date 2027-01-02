import { useEffect, useState, type FormEvent } from "react";

import { ApiError } from "../../api/client";
import { meetingsApi, MEETING_STATUS_LABELS, type ActionItem, type ExportFormat, type Meeting, type MeetingStatus, type SummaryExtraction } from "../../api/meetings";
import { tasksApi, type Assignable } from "../../api/tasks";
import { describeError } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Badge, type BadgeTone } from "../ui/Badge";
import { Button } from "../ui/Button";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { Input, Select, Textarea } from "../ui/Field";
import { Modal } from "../ui/Modal";
import { useToast } from "../ui/Toast";

interface Props {
  open: boolean;
  onClose: () => void;
  onChanged: () => void;
  meeting: Meeting | null;
  canManage: boolean;
  canDecide: boolean;
}

const ACTION_TONE: Record<ActionItem["status"], BadgeTone> = { proposed: "warning", approved: "success", rejected: "neutral" };
const EXPORTS: { format: ExportFormat; label: string }[] = [
  { format: "docx", label: "Word (.docx)" },
  { format: "pdf", label: "PDF" },
  { format: "xlsx", label: "Excel (.xlsx)" },
];

function toLocalInput(local: string | null): string {
  return local ?? "";
}

export function MeetingDialog({ open, onClose, onChanged, meeting, canManage, canDecide }: Props) {
  const { notify } = useToast();
  const isNew = meeting === null;
  const [title, setTitle] = useState("");
  const [status, setStatus] = useState<MeetingStatus>("scheduled");
  const [startsAt, setStartsAt] = useState("");
  const [location, setLocation] = useState("");
  const [attendees, setAttendees] = useState("");
  const [agenda, setAgenda] = useState("");
  const [notes, setNotes] = useState("");
  const [summary, setSummary] = useState("");
  const [current, setCurrent] = useState<Meeting | null>(meeting);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [titleError, setTitleError] = useState<string | null>(null);
  const [assignable, setAssignable] = useState<Assignable[]>([]);
  const [actionTitle, setActionTitle] = useState("");
  const [actionOwner, setActionOwner] = useState("");
  const [actionDue, setActionDue] = useState("");
  const [actionPriority, setActionPriority] = useState("medium");
  const [summaryNote, setSummaryNote] = useState<string | null>(null);
  const [draft, setDraft] = useState<Extract<SummaryExtraction, { status: "completed" }>["data"] | null>(null);
  const [drafting, setDrafting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (!open) return;
    setCurrent(meeting);
    setTitle(meeting?.title ?? "");
    setStatus(meeting?.status ?? "scheduled");
    setStartsAt(toLocalInput(meeting?.starts_local ?? null));
    setLocation(meeting?.location ?? "");
    setAttendees((meeting?.attendees ?? []).join(", "));
    setAgenda(meeting?.agenda ?? "");
    setNotes(meeting?.notes ?? "");
    setSummary(meeting?.summary ?? "");
    setError(null);
    setSummaryNote(null);
    if (canManage) tasksApi.assignable().then(setAssignable).catch(() => setAssignable([]));
  }, [open, meeting, canManage]);

  const parseAttendees = () => attendees.split(/[\s,;]+/).map((a) => a.trim()).filter(Boolean);

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (!title.trim()) {
      setTitleError("Give the meeting a title.");
      return;
    }
    setTitleError(null);
    setBusy(true);
    try {
      const body = {
        title: title.trim(),
        status,
        starts_at: startsAt || null,
        location,
        attendees: parseAttendees(),
        agenda,
        notes,
      };
      if (isNew) {
        await meetingsApi.create(body);
        notify({ tone: "success", title: "Meeting saved" });
      } else {
        await meetingsApi.update(meeting!.id, { ...body, summary });
        notify({ tone: "success", title: "Meeting saved" });
      }
      onChanged();
      onClose();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const refreshCurrent = async (updated: Meeting) => {
    setCurrent(updated);
    onChanged();
  };

  const onUpload = async (file: File | undefined) => {
    if (!file || !current) return;
    try {
      await refreshCurrent(await meetingsApi.uploadTranscript(current.id, file));
      notify({ tone: "success", title: "Transcript saved", message: file.name });
    } catch (err) {
      notify({ tone: "danger", title: "Could not upload", message: err instanceof ApiError ? err.message : describeError(err) });
    }
  };

  const draftAgenda = async () => {
    if (!current) return;
    try {
      setAgenda(await meetingsApi.agendaDraft(current.id));
      notify({ tone: "info", title: "Draft agenda added", message: "Review it, then save the meeting." });
    } catch (err) {
      notify({ tone: "danger", title: "Could not draft agenda", message: describeError(err) });
    }
  };

  const askSummary = async () => {
    if (!current) return;
    setDrafting(true);
    setDraft(null);
    setSummaryNote(null);
    try {
      const result = await meetingsApi.extractSummary(current.id);
      if (result.status === "completed") setDraft(result.data);
      else setSummaryNote(result.reason);
    } catch (err) {
      setSummaryNote(describeError(err));
    } finally {
      setDrafting(false);
    }
  };

  /** Adds the AI draft's action items as proposed actions. Nothing becomes a task until the founder approves. */
  const proposeDraftActions = async () => {
    if (!current || !draft) return;
    const failed: typeof draft.action_items = [];
    let added = 0;
    for (const item of draft.action_items) {
      // The draft names the owner as text, and an action stores an owner account. Keep the name visible in the title.
      const parts = [item.owner ? `${item.owner}: ${item.title}` : item.title, item.due ? `(due ${item.due})` : ""].filter(Boolean);
      try {
        await meetingsApi.addActionItem(current.id, { title: parts.join(" ").slice(0, 200), priority: "medium" });
        added += 1;
      } catch {
        failed.push(item);
      }
    }
    const fresh = await meetingsApi.get(current.id);
    await refreshCurrent(fresh);
    setDraft(failed.length > 0 ? { ...draft, action_items: failed } : null);
    if (failed.length > 0) {
      notify({ tone: "danger", title: `Proposed ${added}, ${failed.length} failed`, message: "The rest are still listed in the AI draft. Try them again." });
    } else {
      notify({ tone: "success", title: `Proposed ${added} action${added === 1 ? "" : "s"}`, message: "They become tasks only after the founder approves them." });
    }
  };

  const addAction = async () => {
    if (!current || !actionTitle.trim()) return;
    try {
      await meetingsApi.addActionItem(current.id, {
        title: actionTitle.trim(),
        owner_id: actionOwner ? Number(actionOwner) : null,
        due_at: actionDue || null,
        priority: actionPriority,
      });
      setActionTitle("");
      setActionOwner("");
      setActionDue("");
      setActionPriority("medium");
      const fresh = await meetingsApi.get(current.id);
      await refreshCurrent(fresh);
    } catch (err) {
      notify({ tone: "danger", title: "Could not add the action", message: describeError(err) });
    }
  };

  const decide = async (item: ActionItem, approve: boolean) => {
    if (!current) return;
    try {
      if (approve) {
        const result = await meetingsApi.approveActionItem(item.id);
        notify({ tone: "success", title: "Task created", message: result.task.title });
      } else {
        await meetingsApi.rejectActionItem(item.id);
        notify({ tone: "info", title: "Action rejected" });
      }
      await refreshCurrent(await meetingsApi.get(current.id));
    } catch (err) {
      notify({ tone: "danger", title: "Could not update the action", message: describeError(err) });
    }
  };

  const removeAction = async (item: ActionItem) => {
    if (!current) return;
    try {
      await meetingsApi.deleteActionItem(item.id);
      await refreshCurrent(await meetingsApi.get(current.id));
    } catch (err) {
      notify({ tone: "danger", title: "Could not remove the action", message: describeError(err) });
    }
  };

  const onDelete = async () => {
    if (!current) return;
    setBusy(true);
    try {
      await meetingsApi.remove(current.id);
      notify({ tone: "success", title: "Meeting deleted" });
      setConfirmDelete(false);
      onChanged();
      onClose();
    } catch (err) {
      notify({ tone: "danger", title: "Could not delete", message: describeError(err) });
    } finally {
      setBusy(false);
    }
  };

  const readOnly = !canManage;
  const actions = current?.action_items ?? [];

  return (
    <>
      <Modal
        open={open}
        onClose={onClose}
        title={readOnly ? "Meeting" : isNew ? "New meeting" : "Meeting record"}
        description={readOnly ? "You can see the agenda and the actions assigned to you." : undefined}
        size="lg"
        footer={
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            {!isNew && canManage && current ? (
              <Button variant="danger" size="sm" onClick={() => setConfirmDelete(true)} disabled={busy}>Delete</Button>
            ) : <span />}
            <div className="flex gap-2">
              <Button variant="secondary" onClick={onClose}>{readOnly ? "Close" : "Cancel"}</Button>
              {canManage && <Button type="submit" form="meeting-form" loading={busy}>{isNew ? "Create meeting" : "Save"}</Button>}
            </div>
          </div>
        }
      >
        <form id="meeting-form" onSubmit={save} noValidate className="flex flex-col gap-4">
          {error && <Alert tone="danger">{error}</Alert>}
          <Input
            label="Title"
            name="title"
            value={title}
            onChange={(e) => {
              setTitle(e.target.value);
              if (titleError) setTitleError(null);
            }}
            error={titleError}
            disabled={readOnly}
            maxLength={200}
          />
          <div className="grid gap-4 sm:grid-cols-3">
            <Select label="Status" name="status" value={status} onChange={(e) => setStatus(e.target.value as MeetingStatus)} disabled={readOnly}>
              {(Object.keys(MEETING_STATUS_LABELS) as MeetingStatus[]).map((s) => <option key={s} value={s}>{MEETING_STATUS_LABELS[s]}</option>)}
            </Select>
            <Input label="Starts" name="starts_at" type="datetime-local" value={startsAt} onChange={(e) => setStartsAt(e.target.value)} disabled={readOnly} hint="In your time zone." />
            <Input label="Location" name="location" value={location} onChange={(e) => setLocation(e.target.value)} disabled={readOnly} maxLength={200} />
          </div>
          {!readOnly && (
            <Input label="Attendees" name="attendees" value={attendees} onChange={(e) => setAttendees(e.target.value)} hint="Email addresses, separated by commas." />
          )}

          <div className="flex flex-col gap-2">
            <Textarea label="Agenda" name="agenda" value={agenda} onChange={(e) => setAgenda(e.target.value)} disabled={readOnly} rows={6} maxLength={20000} />
            {!isNew && canManage && (
              <div>
                <Button size="sm" variant="secondary" onClick={() => void draftAgenda()}>Draft agenda from open actions and requests</Button>
                <span className="ml-2 text-xs text-slate-500">Adds a draft into the box above. Nothing is saved until you save.</span>
              </div>
            )}
          </div>

          {canManage && (
            <Textarea label="Notes" name="notes" value={notes} onChange={(e) => setNotes(e.target.value)} rows={6} maxLength={50000} />
          )}

          {!isNew && canManage && current && (
            <section aria-label="Transcript and summary" className="flex flex-col gap-3 rounded-lg border border-slate-200 p-4 dark:border-slate-800">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Transcript</h3>
              <p className="text-xs text-slate-500">
                {current.has_transcript ? `Saved: ${current.transcript_filename || "transcript"}` : "No transcript yet."} Upload a .txt or .docx file up to 10 MB.
              </p>
              <input
                type="file"
                accept=".txt,.docx"
                aria-label="Upload transcript"
                onChange={(e) => void onUpload(e.target.files?.[0])}
                className="text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-sm file:font-medium dark:text-slate-300 dark:file:bg-slate-800"
              />
              <Textarea label="Summary" name="summary" value={summary} onChange={(e) => setSummary(e.target.value)} rows={4} maxLength={20000} hint="Write it by hand, or draft it with AI and review the draft before using it." />
              <div className="flex items-center gap-2">
                <Button size="sm" variant="ghost" onClick={() => void askSummary()} loading={drafting}>Draft summary with AI</Button>
                {summaryNote && <span className="text-xs text-slate-500">{summaryNote}</span>}
              </div>
              {draft && (
                <div aria-label="AI draft" className="flex flex-col gap-3 rounded-md bg-slate-50 p-3 text-sm dark:bg-slate-900">
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">AI draft, not saved yet</p>
                  <p className="whitespace-pre-wrap text-slate-800 dark:text-slate-100">{draft.summary || "No summary found in the text."}</p>
                  {draft.decisions.length > 0 && (
                    <div>
                      <p className="font-medium text-slate-700 dark:text-slate-200">Decisions</p>
                      <ul className="list-disc pl-5 text-slate-600 dark:text-slate-300">{draft.decisions.map((d) => <li key={d}>{d}</li>)}</ul>
                    </div>
                  )}
                  {draft.action_items.length > 0 && (
                    <div>
                      <p className="font-medium text-slate-700 dark:text-slate-200">Possible action items</p>
                      <ul className="list-disc pl-5 text-slate-600 dark:text-slate-300">
                        {draft.action_items.map((a) => (
                          <li key={a.title}>{a.title}{a.owner ? ` · ${a.owner}` : ""}{a.due ? ` · due ${a.due}` : ""}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  <div className="flex flex-wrap items-center gap-2">
                    <Button size="sm" onClick={() => { setSummary(draft.summary); setDraft(null); }} disabled={!draft.summary}>Use as summary</Button>
                    {draft.action_items.length > 0 && canManage && (
                      <Button size="sm" variant="secondary" onClick={() => void proposeDraftActions()}>
                        Propose {draft.action_items.length === 1 ? "this action" : `these ${draft.action_items.length} actions`}
                      </Button>
                    )}
                    <Button size="sm" variant="ghost" onClick={() => setDraft(null)}>Discard</Button>
                  </div>
                </div>
              )}
            </section>
          )}

          <section aria-label="Action items" className="flex flex-col gap-3">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Action items</h3>
            {actions.length === 0 && <p className="text-sm text-slate-500">{readOnly ? "No actions are assigned to you from this meeting." : "No action items yet."}</p>}
            <ul className="flex flex-col gap-2">
              {actions.map((a) => (
                <li key={a.id} className="flex flex-col gap-2 rounded-lg border border-slate-200 p-3 sm:flex-row sm:items-center sm:justify-between dark:border-slate-800">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-900 dark:text-slate-100">{a.title}</p>
                    <p className="text-xs text-slate-500">
                      {a.owner?.full_name ?? "Unassigned"}{a.due_local ? ` · due ${a.due_local.replace("T", " ")}` : ""} · {a.priority}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={ACTION_TONE[a.status]}>{a.status}</Badge>
                    {canDecide && a.status === "proposed" && (
                      <>
                        <Button size="sm" onClick={() => void decide(a, true)}>Approve as task</Button>
                        <Button size="sm" variant="secondary" onClick={() => void decide(a, false)}>Reject</Button>
                      </>
                    )}
                    {canManage && a.status === "proposed" && (
                      <Button size="sm" variant="ghost" onClick={() => void removeAction(a)}>Remove</Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
            {canManage && current && (
              <div className="grid gap-3 rounded-lg bg-slate-50 p-3 sm:grid-cols-2 dark:bg-navy-950">
                <Input label="New action" name="action_title" value={actionTitle} onChange={(e) => setActionTitle(e.target.value)} maxLength={200} />
                <Select label="Owner" name="action_owner" value={actionOwner} onChange={(e) => setActionOwner(e.target.value)}>
                  <option value="">Unassigned</option>
                  {assignable.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
                </Select>
                <Input label="Due" name="action_due" type="datetime-local" value={actionDue} onChange={(e) => setActionDue(e.target.value)} />
                <Select label="Priority" name="action_priority" value={actionPriority} onChange={(e) => setActionPriority(e.target.value)}>
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </Select>
                <div className="sm:col-span-2">
                  <Button size="sm" variant="secondary" onClick={() => void addAction()} disabled={!actionTitle.trim()}>Propose action</Button>
                  <span className="ml-2 text-xs text-slate-500">Proposed actions become tasks only after the founder approves them.</span>
                </div>
              </div>
            )}
          </section>

          {!isNew && canManage && current && (
            <section aria-label="Export" className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-medium text-slate-700 dark:text-slate-200">Export record:</span>
              {EXPORTS.map((x) => (
                <a key={x.format} href={meetingsApi.exportUrl(current.id, x.format)} className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800">
                  {x.label}
                </a>
              ))}
            </section>
          )}
        </form>
      </Modal>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this meeting record?"
        message="The record is removed from the list. Tasks already created from it stay in the task manager."
        confirmLabel="Delete"
        tone="danger"
        loading={busy}
        onConfirm={() => void onDelete()}
        onCancel={() => setConfirmDelete(false)}
      />
    </>
  );
}
