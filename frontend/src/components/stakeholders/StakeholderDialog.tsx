import { useEffect, useState, type FormEvent } from "react";

import { stakeholdersApi, CATEGORY_LABELS, REQUEST_STATUS_LABELS, type Category, type Channel, type Project, type SRequest, type Stakeholder, type TimelineEvent } from "../../api/stakeholders";
import { authApi } from "../../api/auth";
import { tasksApi, type Assignable } from "../../api/tasks";
import { describeError } from "../../lib/formErrors";
import { formatInstant } from "../../lib/dates";
import { Alert } from "../ui/Alert";
import { Badge, type BadgeTone } from "../ui/Badge";
import { Button } from "../ui/Button";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { Input, Select, Textarea } from "../ui/Field";
import { Modal } from "../ui/Modal";
import { LoadingState } from "../ui/Spinner";
import { useToast } from "../ui/Toast";

interface Props {
  open: boolean;
  onClose: () => void;
  onChanged: () => void;
  stakeholder: Stakeholder | null;
  projects: Project[];
}

const REQUEST_TONE: Record<SRequest["status"], BadgeTone> = { open: "info", awaiting_response: "warning", responded: "success", closed: "neutral" };
const CHANNELS: Channel[] = ["email", "call", "meeting", "message", "other"];

export function StakeholderDialog({ open, onClose, onChanged, stakeholder, projects }: Props) {
  const { notify } = useToast();
  const isNew = stakeholder === null;
  const [timeZone, setTimeZone] = useState("Asia/Kolkata");
  const [form, setForm] = useState({ name: "", organization: "", role_title: "", email: "", category: "other" as Category, project_id: "" });
  const [current, setCurrent] = useState<Stakeholder | null>(stakeholder);
  const [requests, setRequests] = useState<SRequest[]>([]);
  const [timeline, setTimeline] = useState<TimelineEvent[] | null>(null);
  const [assignable, setAssignable] = useState<Assignable[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [nameError, setNameError] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [comm, setComm] = useState({ channel: "email" as Channel, summary: "", occurred_at: "" });
  const [reqForm, setReqForm] = useState({ title: "", direction: "incoming" as "incoming" | "outgoing", due_at: "", assignee_id: "" });
  const [confirmDelete, setConfirmDelete] = useState(false);

  const load = async (id: number) => {
    const [items, events] = await Promise.all([stakeholdersApi.requests({}), stakeholdersApi.timeline(id)]);
    setRequests(items.filter((r) => r.stakeholder.id === id));
    setTimeline(events);
  };

  useEffect(() => {
    if (!open) return;
    setCurrent(stakeholder);
    setForm({
      name: stakeholder?.name ?? "",
      organization: stakeholder?.organization ?? "",
      role_title: stakeholder?.role_title ?? "",
      email: stakeholder?.email ?? "",
      category: stakeholder?.category ?? "other",
      project_id: stakeholder?.project ? String(stakeholder.project.id) : "",
    });
    setError(null);
    setTimeline(null);
    setRequests([]);
    if (stakeholder) void load(stakeholder.id).catch((err) => notify({ tone: "danger", title: "Could not load details", message: describeError(err) }));
    tasksApi.assignable().then(setAssignable).catch(() => setAssignable([]));
    authApi.getSettings().then((d) => setTimeZone(d.timezone)).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, stakeholder]);

  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm((p) => ({ ...p, [key]: e.target.value }));

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (!form.name.trim()) {
      setNameError("Give the stakeholder a name.");
      return;
    }
    setNameError(null);
    setBusy(true);
    try {
      const body = {
        name: form.name.trim(),
        organization: form.organization,
        role_title: form.role_title,
        email: form.email,
        category: form.category,
        project_id: form.project_id ? Number(form.project_id) : null,
      };
      if (isNew) {
        await stakeholdersApi.create(body);
        notify({ tone: "success", title: "Stakeholder added" });
        onChanged();
        onClose();
      } else {
        const updated = await stakeholdersApi.update(stakeholder!.id, body);
        setCurrent(updated);
        notify({ tone: "success", title: "Saved" });
        onChanged();
      }
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const refreshDetails = async () => {
    if (!current) return;
    await load(current.id);
    onChanged();
  };

  const addNote = async () => {
    if (!current || !note.trim()) return;
    try {
      await stakeholdersApi.addNote(current.id, note.trim());
      setNote("");
      await refreshDetails();
    } catch (err) {
      notify({ tone: "danger", title: "Could not save the note", message: describeError(err) });
    }
  };

  const logComm = async () => {
    if (!current || !comm.summary.trim()) return;
    try {
      await stakeholdersApi.addCommunication(current.id, {
        channel: comm.channel,
        summary: comm.summary.trim(),
        occurred_at: comm.occurred_at || undefined,
      });
      setComm({ channel: "email", summary: "", occurred_at: "" });
      await refreshDetails();
    } catch (err) {
      notify({ tone: "danger", title: "Could not log the communication", message: describeError(err) });
    }
  };

  const addRequest = async () => {
    if (!current || !reqForm.title.trim()) return;
    try {
      await stakeholdersApi.addRequest(current.id, {
        title: reqForm.title.trim(),
        direction: reqForm.direction,
        due_at: reqForm.due_at || null,
        assignee_id: reqForm.assignee_id ? Number(reqForm.assignee_id) : null,
      });
      setReqForm({ title: "", direction: "incoming", due_at: "", assignee_id: "" });
      await refreshDetails();
    } catch (err) {
      notify({ tone: "danger", title: "Could not add the request", message: describeError(err) });
    }
  };

  const setStatus = async (req: SRequest, status: SRequest["status"]) => {
    try {
      await stakeholdersApi.updateRequest(req.id, { status });
      await refreshDetails();
    } catch (err) {
      notify({ tone: "danger", title: "Could not update the request", message: describeError(err) });
    }
  };

  const onDelete = async () => {
    if (!current) return;
    setBusy(true);
    try {
      await stakeholdersApi.remove(current.id);
      notify({ tone: "success", title: "Stakeholder removed" });
      setConfirmDelete(false);
      onChanged();
      onClose();
    } catch (err) {
      notify({ tone: "danger", title: "Could not remove", message: describeError(err) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Modal
        open={open}
        onClose={onClose}
        title={isNew ? "New stakeholder" : current?.name ?? "Stakeholder"}
        description={isNew ? undefined : [current?.organization, current ? CATEGORY_LABELS[current.category] : ""].filter(Boolean).join(" · ")}
        size="lg"
        footer={
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            {!isNew ? <Button variant="danger" size="sm" onClick={() => setConfirmDelete(true)} disabled={busy}>Remove</Button> : <span />}
            <div className="flex gap-2">
              <Button variant="secondary" onClick={onClose}>Close</Button>
              <Button type="submit" form="stakeholder-form" loading={busy}>{isNew ? "Add stakeholder" : "Save details"}</Button>
            </div>
          </div>
        }
      >
        <form id="stakeholder-form" onSubmit={save} noValidate className="flex flex-col gap-4">
          {error && <Alert tone="danger">{error}</Alert>}
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Name"
              name="name"
              value={form.name}
              onChange={(e) => {
                set("name")(e);
                if (nameError) setNameError(null);
              }}
              error={nameError}
              maxLength={120}
            />
            <Input label="Organisation" name="organization" value={form.organization} onChange={set("organization")} maxLength={120} />
            <Input label="Role" name="role_title" value={form.role_title} onChange={set("role_title")} maxLength={120} />
            <Input label="Email" name="email" type="email" value={form.email} onChange={set("email")} maxLength={254} />
            <Select label="Category" name="category" value={form.category} onChange={set("category")}>
              {(Object.keys(CATEGORY_LABELS) as Category[]).map((c) => <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>)}
            </Select>
            <Select label="Project" name="project" value={form.project_id} onChange={set("project_id")}>
              <option value="">No project</option>
              {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </Select>
          </div>
        </form>

        {!isNew && current && (
          <div className="mt-6 flex flex-col gap-6 border-t border-slate-200 pt-6 dark:border-slate-800">
            <section aria-label="Requests" className="flex flex-col gap-3">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Requests</h3>
              {requests.length === 0 && <p className="text-sm text-slate-500">No requests yet.</p>}
              <ul className="flex flex-col gap-2">
                {requests.map((r) => (
                  <li key={r.id} className="flex flex-col gap-1 rounded-lg border border-slate-200 p-3 sm:flex-row sm:items-center sm:justify-between dark:border-slate-800">
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-slate-900 dark:text-slate-100">{r.title}</p>
                      <p className="text-xs text-slate-500">
                        {r.direction === "outgoing" ? "We asked" : "They asked"} · {r.assignee?.full_name ?? "Unassigned"}
                        {r.due_local ? ` · due ${r.due_local.replace("T", " ")}` : ""}
                        {r.is_overdue ? " · overdue" : ""}
                      </p>
                      {r.response && <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">Response: {r.response}</p>}
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={REQUEST_TONE[r.status]}>{REQUEST_STATUS_LABELS[r.status]}</Badge>
                      {r.status !== "closed" && r.status !== "responded" && (
                        <Button size="sm" variant="ghost" onClick={() => void setStatus(r, "closed")}>Close</Button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
              <div className="grid gap-3 rounded-lg bg-slate-50 p-3 sm:grid-cols-2 dark:bg-navy-950">
                <Input label="New request" name="req_title" value={reqForm.title} onChange={(e) => setReqForm((p) => ({ ...p, title: e.target.value }))} maxLength={200} />
                <Select label="Direction" name="req_direction" value={reqForm.direction} onChange={(e) => setReqForm((p) => ({ ...p, direction: e.target.value as "incoming" | "outgoing" }))}>
                  <option value="incoming">They asked us</option>
                  <option value="outgoing">We asked them</option>
                </Select>
                <Input label="Due" name="req_due" type="datetime-local" value={reqForm.due_at} onChange={(e) => setReqForm((p) => ({ ...p, due_at: e.target.value }))} hint="In your time zone." />
                <Select label="Owner" name="req_assignee" value={reqForm.assignee_id} onChange={(e) => setReqForm((p) => ({ ...p, assignee_id: e.target.value }))}>
                  <option value="">Unassigned</option>
                  {assignable.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
                </Select>
                <div className="sm:col-span-2">
                  <Button size="sm" variant="secondary" onClick={() => void addRequest()} disabled={!reqForm.title.trim()}>Add request</Button>
                </div>
              </div>
            </section>

            <section aria-label="Notes and communications" className="grid gap-4 md:grid-cols-2">
              <div className="flex flex-col gap-2">
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Add a note</h3>
                <Textarea label="Note" name="note" value={note} onChange={(e) => setNote(e.target.value)} rows={3} maxLength={5000} />
                <Button size="sm" variant="secondary" className="self-start" onClick={() => void addNote()} disabled={!note.trim()}>Save note</Button>
              </div>
              <div className="flex flex-col gap-2">
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Log a communication</h3>
                <div className="grid grid-cols-2 gap-2">
                  <Select label="Channel" name="comm_channel" value={comm.channel} onChange={(e) => setComm((p) => ({ ...p, channel: e.target.value as Channel }))}>
                    {CHANNELS.map((c) => <option key={c} value={c}>{c}</option>)}
                  </Select>
                  <Input label="When" name="comm_when" type="datetime-local" value={comm.occurred_at} onChange={(e) => setComm((p) => ({ ...p, occurred_at: e.target.value }))} />
                </div>
                <Textarea label="Summary" name="comm_summary" value={comm.summary} onChange={(e) => setComm((p) => ({ ...p, summary: e.target.value }))} rows={2} maxLength={2000} />
                <Button size="sm" variant="secondary" className="self-start" onClick={() => void logComm()} disabled={!comm.summary.trim()}>Log it</Button>
              </div>
            </section>

            <section aria-label="Activity timeline" className="flex flex-col gap-2">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Activity</h3>
              {timeline === null ? (
                <LoadingState label="Loading activity…" />
              ) : (
                <ol className="flex flex-col gap-2 text-sm">
                  {timeline.map((e, i) => (
                    <li key={`${e.kind}-${e.at}-${i}`} className="border-l-2 border-slate-200 pl-3 dark:border-slate-700">
                      <p className="text-slate-800 dark:text-slate-200">{e.text}</p>
                      <p className="text-xs text-slate-500">
                        {e.kind.replace(":", " · ")}{e.actor ? ` · ${e.actor}` : ""}{e.at ? ` · ${formatInstant(e.at, timeZone, { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" })}` : ""}
                      </p>
                    </li>
                  ))}
                </ol>
              )}
            </section>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={confirmDelete}
        title="Remove this stakeholder?"
        message="They disappear from the list. Their notes, communications and requests are kept on record."
        confirmLabel="Remove"
        tone="danger"
        loading={busy}
        onConfirm={() => void onDelete()}
        onCancel={() => setConfirmDelete(false)}
      />
    </>
  );
}
