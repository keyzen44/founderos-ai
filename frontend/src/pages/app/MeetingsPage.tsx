import { useEffect, useState } from "react";

import { meetingsApi, MEETING_STATUS_LABELS, type Meeting, type MeetingStatus } from "../../api/meetings";
import { MeetingDialog } from "../../components/meetings/MeetingDialog";
import { PageHeader } from "../../components/shared/PageHeader";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Input, Select } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";
import { formatYmd, ymdOf } from "../../lib/dates";

const STATUS_TONE: Record<MeetingStatus, BadgeTone> = { scheduled: "info", held: "success", cancelled: "neutral" };

export default function MeetingsPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("meetings:manage");
  const canDecide = hasPermission("approvals:decide");

  const [q, setQ] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [status, setStatus] = useState("");
  const [meetings, setMeetings] = useState<Meeting[] | null>(null);
  const [timezone, setTimezone] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [selected, setSelected] = useState<Meeting | null>(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedQ(q), 250);
    return () => window.clearTimeout(t);
  }, [q]);

  useEffect(() => {
    let active = true;
    setError(null);
    meetingsApi
      .list({ q: debouncedQ || undefined, status: status || undefined })
      .then((res) => {
        if (!active) return;
        setMeetings(res.items);
        setTimezone(res.timezone);
      })
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [debouncedQ, status, reloadKey]);

  const refresh = () => setReloadKey((k) => k + 1);
  const dialogOpen = creating || selected !== null;

  return (
    <>
      <PageHeader
        eyebrow="Meetings"
        title="Meeting records"
        description={
          canManage
            ? `Agendas, notes, transcripts and actions. Times are in ${timezone || "your time zone"}.`
            : "Your upcoming and recent meetings, with the actions assigned to you."
        }
        actions={canManage ? <Button onClick={() => setCreating(true)}>New meeting</Button> : undefined}
      />

      <Card bodyClassName="p-0">
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-end dark:border-slate-800">
          <div className="flex-1">
            <Input label="Search" name="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={canManage ? "Title, notes, agenda or transcript" : "Title or agenda"} maxLength={120} />
          </div>
          <div className="w-full sm:w-48">
            <Select label="Status" name="status" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">Any status</option>
              {(Object.keys(MEETING_STATUS_LABELS) as MeetingStatus[]).map((s) => <option key={s} value={s}>{MEETING_STATUS_LABELS[s]}</option>)}
            </Select>
          </div>
        </div>

        {error ? (
          <div className="p-4"><ErrorState title="Could not load meetings" message={error} onRetry={refresh} /></div>
        ) : meetings === null ? (
          <div className="p-4"><LoadingState label="Loading meetings…" /></div>
        ) : meetings.length === 0 ? (
          <div className="p-4">
            <EmptyState
              icon="meetings"
              title="No meetings found"
              description={q || status ? "Nothing matches these filters." : canManage ? "Record a meeting to keep its agenda, notes and actions together." : "No meetings with actions assigned to you yet."}
              action={canManage && !q && !status ? <Button size="sm" onClick={() => setCreating(true)}>New meeting</Button> : undefined}
            />
          </div>
        ) : (
          <ul aria-label="Meetings" className="divide-y divide-slate-100 dark:divide-slate-800">
            {meetings.map((m) => {
              const open = m.action_items.filter((a) => a.status !== "rejected").length;
              return (
                <li key={m.id}>
                  <button type="button" onClick={() => setSelected(m)} className="flex w-full flex-col gap-2 px-4 py-3 text-left transition-colors hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none dark:hover:bg-slate-800/60 sm:flex-row sm:items-center sm:justify-between">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{m.title}</p>
                      <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                        {m.starts_local ? formatYmd(ymdOf(m.starts_local), { weekday: "short", day: "numeric", month: "short", year: "numeric" }) + ` · ${m.starts_local.slice(11, 16)}` : "No date set"}
                        {m.location ? ` · ${m.location}` : ""}
                        {open > 0 ? ` · ${open} action${open === 1 ? "" : "s"}` : ""}
                      </p>
                    </div>
                    <Badge tone={STATUS_TONE[m.status]}>{MEETING_STATUS_LABELS[m.status]}</Badge>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <MeetingDialog
        open={dialogOpen}
        onClose={() => {
          setCreating(false);
          setSelected(null);
        }}
        onChanged={refresh}
        meeting={creating ? null : selected}
        canManage={canManage}
        canDecide={canDecide}
      />
    </>
  );
}
