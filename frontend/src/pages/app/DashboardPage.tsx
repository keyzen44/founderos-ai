import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { dashboardApi, type BriefingData, type DashboardData } from "../../api/dashboard";
import { PRIORITY_LABELS, type Task } from "../../api/tasks";
import { SuggestedActionsCard } from "../../components/ai/SuggestedActionsCard";
import { AssistRequestsCard } from "../../components/ai/AssistRequestsCard";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { buttonClasses } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";
import { formatDue, formatInstant, formatYmd, timeOf, todayYmd, ymdOf } from "../../lib/dates";

const PRIORITY_TONE: Record<Task["priority"], BadgeTone> = { critical: "danger", high: "warning", medium: "info", low: "neutral" };

function greeting(now: Date): string {
  const hour = now.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export default function DashboardPage() {
  const { user, hasPermission } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [briefing, setBriefing] = useState<BriefingData | null>(null);

  const load = useCallback(() => {
    setError(null);
    dashboardApi
      .get()
      .then(setData)
      .catch((err) => setError(describeError(err)));
    dashboardApi
      .briefing()
      .then((b) => setBriefing(b))
      .catch(() => setBriefing(null));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const firstName = user?.full_name.split(" ")[0] ?? "";
  const canCreateTask = hasPermission("tasks:manage");
  const canCreateEvent = hasPermission("calendar:manage");
  const [suggestionsKey, setSuggestionsKey] = useState(0);
  const canSchedule = hasPermission("calendar:manage");

  return (
    <>
      <PageHeader
        eyebrow="Overview"
        title={`${greeting(new Date())}${firstName ? `, ${firstName}` : ""}`}
        description={data ? `Here is your day in ${data.timezone}.` : "Loading your day…"}
        actions={
          <>
            {canSchedule && <Link to="/app/calendar" className={buttonClasses({ variant: "secondary", size: "md" })}>Schedule</Link>}
            {canCreateTask && <Link to="/app/tasks" className={buttonClasses({ variant: "primary", size: "md" })}>New task</Link>}
          </>
        }
      />

      {error ? (
        <ErrorState title="Could not load your dashboard" message={error} onRetry={load} />
      ) : !data ? (
        <LoadingState label="Loading your dashboard…" />
      ) : (
        <div className="flex flex-col gap-5">
          <section aria-label="Key numbers" className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <Stat label="Meetings today" value={data.counts.meetings_today} />
            <Stat label="Open tasks" value={data.counts.open_tasks} />
            <Stat label="Due today" value={data.counts.due_today} />
            <Stat label="Overdue" value={data.counts.overdue_tasks} tone={data.counts.overdue_tasks > 0 ? "danger" : undefined} />
            <Stat label="Blocked" value={data.counts.blocked_tasks} tone={data.counts.blocked_tasks > 0 ? "warning" : undefined} />
          </section>

          {data.attention.length > 0 && (
            <Alert tone="warning" title="Needs attention">
              <ul className="list-disc pl-5">
                {data.attention.map((a) => (
                  <li key={a.kind + a.message}>{a.message}</li>
                ))}
              </ul>
            </Alert>
          )}

          <div className="grid gap-5 lg:grid-cols-3">
            <Card title="Today's meetings" description={formatYmd(todayYmd(data.timezone), { weekday: "long", day: "numeric", month: "long" })} className="lg:col-span-2">
              {data.today_meetings.length === 0 ? (
                <EmptyState icon="calendar" title="No meetings today" description="Your calendar is clear for the rest of the day." />
              ) : (
                <ul className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.today_meetings.map((m) => (
                    <li key={`${m.event_id}-${m.occurrence_start}`} className="flex items-center justify-between gap-3 py-3">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{m.title}</p>
                        <p className="truncate text-xs text-slate-500">{m.location || "No location"}{m.is_recurring ? " · repeats" : ""}</p>
                      </div>
                      <span className="shrink-0 text-sm font-medium tabular-nums text-slate-700 dark:text-slate-200">
                        {timeOf(m.occurrence_starts_local)}–{timeOf(m.occurrence_ends_local)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              {data.conflicts_today.length > 0 && (
                <p className="mt-3 text-xs text-amber-700 dark:text-amber-300">
                  {data.conflicts_today.length} overlapping pair(s) today: {data.conflicts_today.map((c) => `${c.first} / ${c.second}`).join("; ")}
                </p>
              )}
            </Card>

            <div className="flex flex-col gap-5">
              <Card title="Pending approvals" description="Items waiting for your decision.">
                <p className="text-sm text-slate-600 dark:text-slate-300">
                  {data.pending_approvals.count === null
                    ? data.pending_approvals.reason ?? "Not available yet."
                    : data.pending_approvals.count === 0
                      ? "Nothing is waiting for a decision."
                      : `${data.pending_approvals.count} waiting for a decision.`}
                </p>
              </Card>
              <AssistRequestsCard onQueued={() => setSuggestionsKey((k) => k + 1)} canTasks={canCreateTask} canCalendar={canCreateEvent} />
              <SuggestedActionsCard reloadKey={suggestionsKey} />
              <Card title="Briefing" description="Facts from your own records. The assistant may add a short summary.">
                {!briefing ? (
                  <p className="text-sm text-slate-500 dark:text-slate-400">The briefing could not be loaded.</p>
                ) : (
                  <div className="flex flex-col gap-3">
                    {briefing.narrative && <p className="text-sm text-slate-800 dark:text-slate-100">{briefing.narrative}</p>}
                    <ul className="flex flex-col gap-1 text-sm text-slate-600 dark:text-slate-300">
                      {briefing.facts.map((f) => <li key={f}>{f}</li>)}
                    </ul>
                    {briefing.status === "facts_only" && briefing.reason && (
                      <p className="text-xs text-slate-500 dark:text-slate-400">Summary unavailable: {briefing.reason}</p>
                    )}
                  </div>
                )}
              </Card>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <TaskCard title="Priority tasks" empty="No open priority tasks." tasks={data.priority_tasks} />
            <TaskCard title="Overdue" empty="Nothing is overdue. Well done." tasks={data.overdue_tasks} overdue />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Coming up" description="The next seven days.">
              {data.upcoming.length === 0 ? (
                <p className="text-sm text-slate-500 dark:text-slate-400">Nothing scheduled in the next seven days.</p>
              ) : (
                <ul className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.upcoming.map((m) => (
                    <li key={`${m.event_id}-${m.occurrence_start}`} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                      <span className="truncate text-slate-800 dark:text-slate-200">{m.title}</span>
                      <span className="shrink-0 text-xs text-slate-500">{formatYmd(ymdOf(m.occurrence_starts_local), { day: "numeric", month: "short" })}, {timeOf(m.occurrence_starts_local)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Recent activity" description="Changes to records you can see.">
              {data.activity.length === 0 ? (
                <p className="text-sm text-slate-500 dark:text-slate-400">No activity yet. Changes will appear here.</p>
              ) : (
                <ul className="flex flex-col gap-2.5 text-sm">
                  {data.activity.map((a, i) => (
                    <li key={`${a.kind}-${a.entity_id}-${a.created_at}-${i}`} className="text-slate-600 dark:text-slate-300">
                      <span className="font-medium text-slate-800 dark:text-slate-100">{a.actor ?? "Someone"}</span> {a.action.replace(/_/g, " ")} <span className="font-medium">{a.title}</span>
                      <span className="block text-xs text-slate-500">{a.kind === "calendar" ? "Calendar" : "Task"} · {formatInstant(a.created_at, data.timezone, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </>
  );
}

function Stat({ label, value, tone }: { label: string; value: number; tone?: "danger" | "warning" }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-navy-900">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</p>
      <p className={`mt-1 text-2xl font-semibold tabular-nums ${tone === "danger" ? "text-rose-600 dark:text-rose-400" : tone === "warning" ? "text-amber-600 dark:text-amber-400" : "text-slate-900 dark:text-white"}`}>{value}</p>
    </div>
  );
}

function TaskCard({ title, empty, tasks, overdue = false }: { title: string; empty: string; tasks: Task[]; overdue?: boolean }) {
  return (
    <Card title={title}>
      {tasks.length === 0 ? (
        <p className="text-sm text-slate-500 dark:text-slate-400">{empty}</p>
      ) : (
        <ul className="divide-y divide-slate-100 dark:divide-slate-800">
          {tasks.map((t) => (
            <li key={t.id} className="flex items-center justify-between gap-3 py-2.5">
              <div className="min-w-0">
                <Link to="/app/tasks" className="-my-1 block truncate py-1 text-sm font-medium text-slate-900 hover:text-indigo-600 dark:text-slate-100 dark:hover:text-indigo-300">{t.title}</Link>
                <p className="truncate text-xs text-slate-500">{t.assignee?.full_name ?? "Unassigned"} · {formatDue(t.due_local)}</p>
              </div>
              {overdue ? <Badge tone="danger">Overdue</Badge> : <Badge tone={PRIORITY_TONE[t.priority]}>{PRIORITY_LABELS[t.priority]}</Badge>}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
