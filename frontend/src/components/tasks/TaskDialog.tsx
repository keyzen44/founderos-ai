import { useEffect, useState, type FormEvent } from "react";

import { ApiError } from "../../api/client";
import { PRIORITY_LABELS, STATUS_LABELS, tasksApi, type Assignable, type Task, type TaskHistoryItem, type TaskInput, type TaskPriority, type TaskStatus } from "../../api/tasks";
import { describeError } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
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
  /** null = create a new task. */
  task: Task | null;
  canManage: boolean;
  /** Team members may update progress on tasks assigned to them. */
  canProgress: boolean;
  currentUserId: number | null;
}

interface FormState {
  title: string;
  description: string;
  status: TaskStatus;
  priority: TaskPriority;
  assignee_id: string;
  due_at: string;
  recurrence: "none" | "daily" | "weekly" | "monthly";
}

function toForm(task: Task | null): FormState {
  return {
    title: task?.title ?? "",
    description: task?.description ?? "",
    status: task?.status ?? "not_started",
    priority: task?.priority ?? "medium",
    assignee_id: task?.assignee ? String(task.assignee.id) : "",
    due_at: task?.due_local ?? "",
    recurrence: task?.recurrence ?? "none",
  };
}

export function TaskDialog({ open, onClose, onChanged, task, canManage, canProgress, currentUserId }: Props) {
  const { notify } = useToast();
  const isNew = task === null;
  const [form, setForm] = useState<FormState>(() => toForm(task));
  const [assignable, setAssignable] = useState<Assignable[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [titleError, setTitleError] = useState<string | null>(null);
  const [subtaskTitle, setSubtaskTitle] = useState("");
  const [comment, setComment] = useState("");
  const [current, setCurrent] = useState<Task | null>(task);
  const [history, setHistory] = useState<TaskHistoryItem[] | null>(null);
  const [showHistory, setShowHistory] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (!open) return;
    setForm(toForm(task));
    setCurrent(task);
    setError(null);
    setHistory(null);
    setShowHistory(false);
    if (task && task.id) {
      // Refresh so comments and history reflect the latest state.
      tasksApi.get(task.id).then(setCurrent).catch(() => undefined);
    }
    if (canManage) {
      tasksApi.assignable().then(setAssignable).catch(() => setAssignable([]));
    }
  }, [open, task, canManage]);

  const set = (key: keyof FormState) => (e: { target: { value: string } }) =>
    setForm((prev) => ({ ...prev, [key]: e.target.value }));

  const readOnlyFields = !canManage;
  const canEditSubtasks = canManage || canProgress;

  const buildPatch = (): Partial<TaskInput> => {
    if (!current) return {};
    if (!canManage) return { status: form.status };
    const patch: Partial<TaskInput> = {};
    if (form.title.trim() !== current.title) patch.title = form.title.trim();
    if (form.description !== current.description) patch.description = form.description;
    if (form.status !== current.status) patch.status = form.status;
    if (form.priority !== current.priority) patch.priority = form.priority;
    const assignee = form.assignee_id ? Number(form.assignee_id) : null;
    if (assignee !== (current.assignee?.id ?? null)) patch.assignee_id = assignee;
    const due = form.due_at || null;
    if (due !== (current.due_local ?? null)) patch.due_at = due;
    if (form.recurrence !== current.recurrence) patch.recurrence = form.recurrence;
    return patch;
  };

  const onSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (canManage && !form.title.trim()) {
      // Shown under the field (aria-invalid) so it is announced with the input, not only in a toast.
      setTitleError("Give the task a title.");
      return;
    }
    setTitleError(null);
    setBusy(true);
    try {
      if (isNew) {
        await tasksApi.create({
          title: form.title.trim(),
          description: form.description,
          status: form.status,
          priority: form.priority,
          assignee_id: form.assignee_id ? Number(form.assignee_id) : null,
          due_at: form.due_at || null,
          recurrence: form.recurrence,
        });
        notify({ tone: "success", title: "Task created" });
        onChanged();
        onClose();
        return;
      }
      const patch = buildPatch();
      if (Object.keys(patch).length === 0) {
        onClose();
        return;
      }
      const result = await tasksApi.update(task!.id, patch);
      notify({
        tone: "success",
        title: "Task saved",
        message: result.next_task_id ? "The next recurring instance has been created." : undefined,
      });
      onChanged();
      onClose();
    } catch (err) {
      if (err instanceof ApiError && err.code === "PERMISSION_DENIED") {
        setError(err.message);
      } else {
        setError(describeError(err));
      }
    } finally {
      setBusy(false);
    }
  };

  const refreshCurrent = async (updated: Task) => {
    setCurrent(updated);
    onChanged();
    if (showHistory && task) setHistory(await tasksApi.history(task.id));
  };

  const addSubtask = async () => {
    if (!task || !subtaskTitle.trim()) return;
    try {
      await refreshCurrent(await tasksApi.addSubtask(task.id, subtaskTitle.trim()));
      setSubtaskTitle("");
    } catch (err) {
      notify({ tone: "danger", title: "Could not add subtask", message: describeError(err) });
    }
  };

  const toggleSubtask = async (subtaskId: number, done: boolean) => {
    if (!task) return;
    try {
      await refreshCurrent(await tasksApi.setSubtaskDone(task.id, subtaskId, done));
    } catch (err) {
      notify({ tone: "danger", title: "Could not update subtask", message: describeError(err) });
    }
  };

  const postComment = async () => {
    if (!task || !comment.trim()) return;
    try {
      await refreshCurrent(await tasksApi.comment(task.id, comment.trim()));
      setComment("");
    } catch (err) {
      notify({ tone: "danger", title: "Could not post comment", message: describeError(err) });
    }
  };

  const loadHistory = async () => {
    if (!task) return;
    setShowHistory(true);
    if (history === null) setHistory(await tasksApi.history(task.id));
  };

  const onDelete = async () => {
    if (!task) return;
    setBusy(true);
    try {
      await tasksApi.remove(task.id);
      notify({ tone: "success", title: "Task deleted" });
      setConfirmDelete(false);
      onChanged();
      onClose();
    } catch (err) {
      notify({ tone: "danger", title: "Could not delete", message: describeError(err) });
    } finally {
      setBusy(false);
    }
  };

  const title = isNew ? "New task" : canManage ? "Task details" : "Update your task";

  return (
    <>
      <Modal
        open={open}
        onClose={onClose}
        title={title}
        size="lg"
        footer={
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            {!isNew && canManage ? (
              <Button variant="danger" size="sm" onClick={() => setConfirmDelete(true)} disabled={busy}>
                Delete
              </Button>
            ) : <span />}
            <div className="flex gap-2">
              <Button variant="secondary" onClick={onClose}>{readOnlyFields && !isNew ? "Close" : "Cancel"}</Button>
              <Button type="submit" form="task-form" loading={busy}>{isNew ? "Create task" : "Save"}</Button>
            </div>
          </div>
        }
      >
        <form id="task-form" onSubmit={onSave} noValidate className="flex flex-col gap-4">
          {error && <Alert tone="danger">{error}</Alert>}
          {!canManage && !isNew && (
            <Alert tone="info">As a team member you can change the status of tasks assigned to you. Other fields are managed by the founder or assistant.</Alert>
          )}

          <Input
            label="Title"
            name="title"
            value={form.title}
            onChange={(e) => {
              set("title")(e);
              if (titleError) setTitleError(null);
            }}
            error={titleError}
            disabled={readOnlyFields && !isNew}
            maxLength={200}
          />
          <Textarea label="Details" name="description" value={form.description} onChange={set("description")} disabled={readOnlyFields && !isNew} rows={3} />

          <div className="grid gap-4 sm:grid-cols-2">
            <Select label="Status" name="status" value={form.status} onChange={set("status")} disabled={isNew ? false : !canProgress}>
              {(Object.keys(STATUS_LABELS) as TaskStatus[]).map((s) => (
                <option key={s} value={s}>{STATUS_LABELS[s]}</option>
              ))}
            </Select>
            <Select label="Priority" name="priority" value={form.priority} onChange={set("priority")} disabled={readOnlyFields}>
              {(Object.keys(PRIORITY_LABELS) as TaskPriority[]).map((p) => (
                <option key={p} value={p}>{PRIORITY_LABELS[p]}</option>
              ))}
            </Select>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Select label="Owner" name="assignee" value={form.assignee_id} onChange={set("assignee_id")} disabled={readOnlyFields}>
              <option value="">Unassigned</option>
              {assignable.map((u) => (
                <option key={u.id} value={u.id}>{u.full_name}{u.id === currentUserId ? " (you)" : ""}</option>
              ))}
            </Select>
            <Input label="Deadline" name="due_at" type="datetime-local" value={form.due_at} onChange={set("due_at")} disabled={readOnlyFields} hint="Shown in your time zone." />
          </div>

          <Select label="Repeats" name="recurrence" value={form.recurrence} onChange={set("recurrence")} disabled={readOnlyFields} hint={form.recurrence !== "none" ? "A new task is created when this one is completed." : undefined}>
            <option value="none">Does not repeat</option>
            <option value="daily">Every day</option>
            <option value="weekly">Every week</option>
            <option value="monthly">Every month</option>
          </Select>
        </form>

        {!isNew && current && (
          <div className="mt-6 flex flex-col gap-6 border-t border-slate-200 pt-6 dark:border-slate-800">
            <section aria-label="Subtasks" className="flex flex-col gap-2">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Subtasks {current.subtask_total > 0 && <span className="font-normal text-slate-500">({current.subtask_done}/{current.subtask_total})</span>}
              </h3>
              {current.subtasks.map((s) => (
                <label key={s.id} className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-200">
                  <input type="checkbox" checked={s.is_done} disabled={!canEditSubtasks} onChange={(e) => void toggleSubtask(s.id, e.target.checked)} className="h-4 w-4 rounded border-slate-300 text-indigo-600" />
                  <span className={s.is_done ? "text-slate-400 line-through" : undefined}>{s.title}</span>
                </label>
              ))}
              {canEditSubtasks && (
                <div className="flex gap-2">
                  <input aria-label="New subtask" value={subtaskTitle} onChange={(e) => setSubtaskTitle(e.target.value)} placeholder="Add a subtask" maxLength={200} className="h-9 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-sm dark:border-slate-700 dark:bg-navy-900" />
                  <Button size="sm" variant="secondary" onClick={() => void addSubtask()} disabled={!subtaskTitle.trim()}>Add</Button>
                </div>
              )}
            </section>

            <section aria-label="Comments" className="flex flex-col gap-2">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Comments</h3>
              {(current.comments ?? []).length === 0 && <p className="text-sm text-slate-500">No comments yet.</p>}
              {(current.comments ?? []).map((c) => (
                <div key={c.id} className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-navy-950">
                  <p className="text-slate-800 dark:text-slate-200">{c.body}</p>
                  <p className="mt-1 text-xs text-slate-500">{c.author?.full_name ?? "Someone"} · {new Date(c.created_at).toLocaleString("en-GB")}</p>
                </div>
              ))}
              <Textarea label="Add a comment" name="comment" value={comment} onChange={(e) => setComment(e.target.value)} rows={2} maxLength={4000} />
              <div>
                <Button size="sm" variant="secondary" onClick={() => void postComment()} disabled={!comment.trim()}>Post comment</Button>
              </div>
            </section>

            <section aria-label="Task history" className="flex flex-col gap-2">
              {!showHistory ? (
                <Button size="sm" variant="ghost" className="self-start" onClick={() => void loadHistory()}>Show change history</Button>
              ) : history === null ? (
                <LoadingState label="Loading history…" />
              ) : (
                <ul className="flex flex-col gap-1.5 text-sm">
                  {history.length === 0 && <li className="text-slate-500">No changes recorded.</li>}
                  {history.map((h) => (
                    <li key={h.id} className="text-slate-600 dark:text-slate-300">
                      <span className="font-medium">{h.actor?.full_name ?? "Someone"}</span> {h.action.replace(/_/g, " ")}
                      <span className="text-xs text-slate-500"> · {new Date(h.created_at).toLocaleString("en-GB")}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this task?"
        message="The task will be removed for everyone. Its history is kept."
        confirmLabel="Delete"
        tone="danger"
        loading={busy}
        onConfirm={() => void onDelete()}
        onCancel={() => setConfirmDelete(false)}
      />
    </>
  );
}
