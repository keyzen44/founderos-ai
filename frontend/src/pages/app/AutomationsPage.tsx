import { useCallback, useEffect, useState } from "react";

import { automationsApi, type Automation, type AutomationRun } from "../../api/automations";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Select } from "../../components/ui/Field";
import { ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useToast } from "../../components/ui/Toast";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";

const STATUS_TONE: Record<AutomationRun["status"], BadgeTone> = { running: "info", succeeded: "success", failed: "danger" };
const TRIGGER_LABEL: Record<AutomationRun["trigger"], string> = { schedule: "Scheduled", manual: "Run by you", retry: "Retry" };

function scheduleText(a: Automation): string {
  const time = a.hour_utc === null ? "" : ` at ${String(a.hour_utc).padStart(2, "0")}:00 UTC`;
  if (a.schedule === "hourly") return "Every hour";
  if (a.schedule === "weekly") return `Every Monday${time}`;
  return `Every day${time}`;
}

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString() : "";
}

export default function AutomationsPage() {
  const { hasPermission } = useAuth();
  const canRead = hasPermission("automations:read");
  const canManage = hasPermission("automations:manage");
  const [items, setItems] = useState<Automation[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    automationsApi.list().then(setItems).catch((err) => setError(describeError(err)));
  }, []);

  useEffect(() => {
    if (canRead) load();
  }, [canRead, load]);

  if (!canRead) {
    return (
      <div>
        <PageHeader eyebrow="Automations" title="Automations" description="Scheduled workflows that send reminders and summaries." />
        <Alert tone="info" title="Founder only">Only the founder can view and change automations.</Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader eyebrow="Automations" title="Automations" description="Scheduled workflows that send reminders and summaries. They read your records and never change data." />
      {error && <ErrorState message={error} onRetry={load} />}
      {!error && items === null && <LoadingState label="Loading automations" />}
      <div className="grid gap-5 lg:grid-cols-2">
        {items?.map((a) => (
          <WorkflowCard key={a.key} automation={a} canManage={canManage} onChanged={(next) => setItems((list) => list?.map((x) => (x.key === next.key ? next : x)) ?? null)} />
        ))}
      </div>
    </div>
  );
}

function WorkflowCard({ automation, canManage, onChanged }: { automation: Automation; canManage: boolean; onChanged: (a: Automation) => void }) {
  const { notify } = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [history, setHistory] = useState<AutomationRun[] | null>(null);
  const [showHistory, setShowHistory] = useState(false);

  const act = async (label: string, fn: () => Promise<void>) => {
    setBusy(label);
    setMessage(null);
    try {
      await fn();
    } catch (err) {
      setMessage(describeError(err));
    } finally {
      setBusy(null);
    }
  };

  const loadHistory = () => automationsApi.executions(automation.key).then(setHistory);

  const toggle = () =>
    act("toggle", async () => {
      onChanged(await automationsApi.update(automation.key, { enabled: !automation.enabled }));
    });

  const setHour = (hour: number) =>
    act("hour", async () => {
      onChanged(await automationsApi.update(automation.key, { hour_utc: hour }));
      notify({ tone: "success", title: "Time saved", message: `${automation.label} now runs at ${String(hour).padStart(2, "0")}:00 UTC.` });
    });

  const runNow = () =>
    act("run", async () => {
      const run = await automationsApi.run(automation.key);
      notify({ tone: run.status === "failed" ? "danger" : "success", title: run.status === "failed" ? "Run failed" : "Run finished", message: run.status === "failed" ? run.error ?? undefined : `${run.created_count} notification(s) created.` });
      onChanged({ ...automation, last_run: run });
      if (showHistory) await loadHistory();
    });

  const retry = (run: AutomationRun) =>
    act(`retry-${run.id}`, async () => {
      const next = await automationsApi.retry(run.id);
      notify({ tone: next.status === "failed" ? "danger" : "success", title: next.status === "failed" ? "Retry failed" : "Retry finished" });
      onChanged({ ...automation, last_run: next });
      await loadHistory();
    });

  const toggleHistory = async () => {
    const next = !showHistory;
    setShowHistory(next);
    if (next) await loadHistory();
  };

  const last = automation.last_run;

  return (
    <Card
      title={automation.label}
      description={automation.description}
      actions={<Badge tone={automation.enabled ? "success" : "neutral"}>{automation.enabled ? "On" : "Off"}</Badge>}
    >
      <div className="flex flex-col gap-4 text-sm">
        <p className="text-slate-600 dark:text-slate-300">{scheduleText(automation)}</p>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          {last ? `Last run ${when(last.started_at)}: ${last.status}${last.status === "failed" ? "" : `, ${last.created_count} notification(s)`}` : "Not run yet."}
        </p>
        {message && <Alert tone="warning">{message}</Alert>}
        {canManage && (
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant={automation.enabled ? "secondary" : "primary"} onClick={() => void toggle()} loading={busy === "toggle"}>
              {automation.enabled ? "Turn off" : "Turn on"}
            </Button>
            <Button size="sm" variant="secondary" onClick={() => void runNow()} loading={busy === "run"} disabled={!automation.enabled}>
              Run now
            </Button>
            {automation.schedule !== "hourly" && (
              <Select
                label="Time (UTC)"
                name={`hour-${automation.key}`}
                value={String(automation.hour_utc ?? 0)}
                onChange={(e) => void setHour(Number(e.target.value))}
                disabled={busy !== null}
                containerClassName="w-40"
              >
                {Array.from({ length: 24 }, (_, h) => (
                  <option key={h} value={h}>{`${String(h).padStart(2, "0")}:00`}</option>
                ))}
              </Select>
            )}
          </div>
        )}
        <div>
          <button type="button" onClick={() => void toggleHistory()} className="inline-flex min-h-6 items-center py-1 text-sm font-medium text-indigo-600 hover:underline dark:text-indigo-400" aria-expanded={showHistory}>
            {showHistory ? "Hide run history" : "Show run history"}
          </button>
          {showHistory && history === null && <LoadingState label="Loading history" />}
          {showHistory && history !== null && history.length === 0 && <p className="mt-2 text-slate-500">No runs yet.</p>}
          {showHistory && history !== null && history.length > 0 && (
            <ul className="mt-2 flex flex-col divide-y divide-slate-100 dark:divide-slate-800">
              {history.map((run) => (
                <li key={run.id} className="flex flex-wrap items-center gap-2 py-2">
                  <Badge tone={STATUS_TONE[run.status]}>{run.status}</Badge>
                  <span className="text-slate-600 dark:text-slate-300">{TRIGGER_LABEL[run.trigger]} · {when(run.started_at)}</span>
                  {run.status === "succeeded" && <span className="text-xs text-slate-500">{run.created_count} created</span>}
                  {run.status === "failed" && run.error && <span className="basis-full text-xs text-rose-600 dark:text-rose-400">{run.error}</span>}
                  {run.status === "failed" && canManage && (
                    <Button size="sm" variant="secondary" onClick={() => void retry(run)} loading={busy === `retry-${run.id}`} disabled={busy !== null}>Retry</Button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </Card>
  );
}
