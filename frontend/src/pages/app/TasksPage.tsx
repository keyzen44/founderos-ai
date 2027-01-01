import { useEffect, useState } from "react";

import { PRIORITY_LABELS, STATUS_LABELS, tasksApi, type Task, type TaskPriority, type TaskStatus, type TaskView } from "../../api/tasks";
import { TaskDialog } from "../../components/tasks/TaskDialog";
import { PageHeader } from "../../components/shared/PageHeader";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Input, Select } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";
import { formatDue } from "../../lib/dates";
import { cn } from "../../lib/cn";

const VIEWS: { key: TaskView; label: string }[] = [
  { key: "all", label: "All" },
  { key: "my", label: "Assigned to me" },
  { key: "team", label: "Team" },
  { key: "founder", label: "Founder focus" },
  { key: "today", label: "Due today" },
  { key: "upcoming", label: "Next 7 days" },
  { key: "overdue", label: "Overdue" },
  { key: "completed", label: "Completed" },
];

const PRIORITY_TONE: Record<TaskPriority, BadgeTone> = { critical: "danger", high: "warning", medium: "info", low: "neutral" };
const STATUS_TONE: Record<TaskStatus, BadgeTone> = {
  not_started: "neutral",
  in_progress: "indigo",
  waiting: "info",
  blocked: "danger",
  completed: "success",
  cancelled: "neutral",
};

export default function TasksPage() {
  const { hasPermission, user } = useAuth();
  const canManage = hasPermission("tasks:manage");
  const canUpdateProgress = hasPermission("tasks:update_progress");

  const [view, setView] = useState<TaskView>("all");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [tasks, setTasks] = useState<Task[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [selected, setSelected] = useState<Task | null>(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedSearch(search), 250);
    return () => window.clearTimeout(t);
  }, [search]);

  useEffect(() => {
    let active = true;
    setError(null);
    tasksApi
      .list({ view, status: status || undefined, priority: priority || undefined, q: debouncedSearch || undefined })
      .then((res) => active && setTasks(res.items))
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [view, status, priority, debouncedSearch, reloadKey]);

  const refresh = () => setReloadKey((k) => k + 1);
  const dialogOpen = creating || selected !== null;
  const canProgressSelected = selected
    ? canManage || (canUpdateProgress && selected.assignee?.id === user?.id)
    : false;

  return (
    <>
      <PageHeader
        eyebrow="Work"
        title="Task manager"
        description="Deadlines, owners and progress. You only see tasks you are allowed to see."
        actions={canManage ? <Button onClick={() => setCreating(true)}>New task</Button> : undefined}
      />

      <div role="tablist" aria-label="Task views" className="mb-4 flex flex-wrap gap-2">
        {VIEWS.map((v) => (
          <button
            key={v.key}
            role="tab"
            type="button"
            aria-selected={view === v.key}
            onClick={() => setView(v.key)}
            className={cn(
              "rounded-full border px-3 py-1.5 text-sm font-medium transition-colors",
              view === v.key
                ? "border-indigo-600 bg-indigo-600 text-white"
                : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-navy-900 dark:text-slate-300 dark:hover:bg-slate-800",
            )}
          >
            {v.label}
          </button>
        ))}
      </div>

      <Card bodyClassName="p-0">
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-end dark:border-slate-800">
          <div className="flex-1">
            <Input label="Search" name="q" type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Title or details" maxLength={120} />
          </div>
          <div className="w-full sm:w-44">
            <Select label="Status" name="status" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">Any status</option>
              {(Object.keys(STATUS_LABELS) as TaskStatus[]).map((s) => (
                <option key={s} value={s}>{STATUS_LABELS[s]}</option>
              ))}
            </Select>
          </div>
          <div className="w-full sm:w-44">
            <Select label="Priority" name="priority" value={priority} onChange={(e) => setPriority(e.target.value)}>
              <option value="">Any priority</option>
              {(Object.keys(PRIORITY_LABELS) as TaskPriority[]).map((p) => (
                <option key={p} value={p}>{PRIORITY_LABELS[p]}</option>
              ))}
            </Select>
          </div>
        </div>

        {error ? (
          <div className="p-4"><ErrorState title="Could not load tasks" message={error} onRetry={refresh} /></div>
        ) : tasks === null ? (
          <div className="p-4"><LoadingState label="Loading tasks…" /></div>
        ) : tasks.length === 0 ? (
          <div className="p-4">
            <EmptyState
              icon="tasks"
              title="No tasks here"
              description={search || status || priority ? "Nothing matches these filters." : "Nothing in this view yet."}
              action={canManage && !search && !status && !priority ? <Button size="sm" onClick={() => setCreating(true)}>Create a task</Button> : undefined}
            />
          </div>
        ) : (
          <ul className="divide-y divide-slate-100 dark:divide-slate-800" aria-label="Tasks">
            {tasks.map((task) => (
              <li key={task.id}>
                <button
                  type="button"
                  onClick={() => setSelected(task)}
                  className="flex w-full flex-col gap-2 px-4 py-3 text-left transition-colors hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none dark:hover:bg-slate-800/60 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{task.title}</p>
                    <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                      {task.assignee ? task.assignee.full_name : "Unassigned"} · {formatDue(task.due_local)}
                      {task.subtask_total > 0 && ` · ${task.subtask_done}/${task.subtask_total} subtasks`}
                      {task.recurrence !== "none" && " · repeats"}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {task.is_overdue && <Badge tone="danger">Overdue</Badge>}
                    <Badge tone={PRIORITY_TONE[task.priority]}>{PRIORITY_LABELS[task.priority]}</Badge>
                    <Badge tone={STATUS_TONE[task.status]}>{STATUS_LABELS[task.status]}</Badge>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <TaskDialog
        open={dialogOpen}
        onClose={() => {
          setCreating(false);
          setSelected(null);
        }}
        onChanged={refresh}
        task={creating ? null : selected}
        canManage={canManage}
        canProgress={canProgressSelected}
        currentUserId={user?.id ?? null}
      />
    </>
  );
}
