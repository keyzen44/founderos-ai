import { useCallback, useEffect, useMemo, useState } from "react";

import { calendarApi, type CalendarItem } from "../../api/calendar";
import { PageHeader } from "../../components/shared/PageHeader";
import { EventDialog } from "../../components/calendar/EventDialog";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Icon } from "../../components/ui/Icon";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";
import { addDays, addMonths, formatYmd, monthGrid, startOfMonth, timeOf, todayYmd, weekDays, ymdOf } from "../../lib/dates";
import { cn } from "../../lib/cn";

type View = "day" | "week" | "month";

const VIEW_LABELS: Record<View, string> = { day: "Day", week: "Week", month: "Month" };
const MONTH_CHIPS = 3;

function rangeFor(view: View, anchor: string): { start: string; end: string; days: string[] } {
  if (view === "day") return { start: anchor, end: addDays(anchor, 1), days: [anchor] };
  if (view === "week") {
    const days = weekDays(anchor);
    return { start: days[0]!, end: addDays(days[0]!, 7), days };
  }
  const days = monthGrid(anchor);
  return { start: days[0]!, end: addDays(days[0]!, 42), days };
}

function headingFor(view: View, anchor: string): string {
  if (view === "day") return formatYmd(anchor, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  if (view === "week") {
    const days = weekDays(anchor);
    return `${formatYmd(days[0]!, { day: "numeric", month: "short" })} – ${formatYmd(days[6]!, { day: "numeric", month: "short", year: "numeric" })}`;
  }
  return formatYmd(startOfMonth(anchor), { month: "long", year: "numeric" });
}

export default function CalendarPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("calendar:manage");
  const [view, setView] = useState<View>("week");
  const [anchor, setAnchor] = useState<string | null>(null);
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [items, setItems] = useState<CalendarItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [editing, setEditing] = useState<CalendarItem | null>(null);
  const [creating, setCreating] = useState<string | null>(null);

  // Anchor on "today" in the user's zone once we know it.
  useEffect(() => {
    if (anchor === null) setAnchor(todayYmd(timezone));
  }, [anchor, timezone]);

  const range = useMemo(() => (anchor ? rangeFor(view, anchor) : null), [view, anchor]);

  const load = useCallback(async () => {
    if (!range) return;
    setError(null);
    try {
      const res = await calendarApi.list(`${range.start}T00:00`, `${range.end}T00:00`);
      setItems(res.items);
      setTimezone(res.timezone);
    } catch (err) {
      setError(describeError(err));
    }
  }, [range]);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  const byDay = useMemo(() => {
    const map = new Map<string, CalendarItem[]>();
    for (const item of items ?? []) {
      const key = ymdOf(item.occurrence_starts_local);
      map.set(key, [...(map.get(key) ?? []), item]);
    }
    for (const list of map.values()) list.sort((a, b) => a.occurrence_starts_local.localeCompare(b.occurrence_starts_local));
    return map;
  }, [items]);

  if (!anchor || !range) return <LoadingState label="Loading calendar…" />;

  const step = (direction: 1 | -1) => {
    if (view === "day") setAnchor(addDays(anchor, direction));
    else if (view === "week") setAnchor(addDays(anchor, 7 * direction));
    else setAnchor(addMonths(anchor, direction));
  };
  const today = todayYmd(timezone);
  const openNew = (day: string) => {
    setEditing(null);
    setCreating(`${day}T09:00`);
  };
  const openEdit = (item: CalendarItem) => {
    setCreating(null);
    setEditing(item);
  };
  const dialogOpen = editing !== null || creating !== null;
  const closeDialog = () => {
    setEditing(null);
    setCreating(null);
  };

  return (
    <>
      <PageHeader
        eyebrow="Schedule"
        title="Calendar"
        description={`Times are shown in ${timezone}. Overlapping meetings are flagged before you save.`}
        actions={
          canManage ? (
            <Button onClick={() => openNew(anchor)}>
              <Icon name="calendar" className="h-4 w-4" /> New event
            </Button>
          ) : undefined
        }
      />

      <Card bodyClassName="p-4 sm:p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => step(-1)} aria-label="Previous">‹</Button>
            <Button variant="secondary" size="sm" onClick={() => setAnchor(today)}>Today</Button>
            <Button variant="secondary" size="sm" onClick={() => step(1)} aria-label="Next">›</Button>
            <h2 className="ml-2 text-base font-semibold text-slate-900 dark:text-slate-100">{headingFor(view, anchor)}</h2>
          </div>
          <div role="group" aria-label="Calendar view" className="inline-flex rounded-lg border border-slate-200 p-0.5 dark:border-slate-700">
            {(Object.keys(VIEW_LABELS) as View[]).map((v) => (
              <button
                key={v}
                type="button"
                aria-pressed={view === v}
                onClick={() => setView(v)}
                className={cn(
                  "rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                  view === v ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800",
                )}
              >
                {VIEW_LABELS[v]}
              </button>
            ))}
          </div>
        </div>

        {error ? (
          <ErrorState title="Could not load the calendar" message={error} onRetry={() => setReloadKey((k) => k + 1)} />
        ) : items === null ? (
          <LoadingState label="Loading events…" />
        ) : view === "day" ? (
          <DayList items={byDay.get(anchor) ?? []} onOpen={openEdit} onNew={() => openNew(anchor)} canManage={canManage} />
        ) : view === "week" ? (
          <WeekGrid days={range.days} byDay={byDay} today={today} onOpen={openEdit} onNew={openNew} canManage={canManage} />
        ) : (
          <MonthGrid days={range.days} anchor={anchor} byDay={byDay} today={today} onOpen={openEdit} onNew={openNew} canManage={canManage} />
        )}
      </Card>

      <EventDialog
        open={dialogOpen}
        onClose={closeDialog}
        onChanged={() => setReloadKey((k) => k + 1)}
        canManage={canManage}
        userTimezone={timezone}
        item={editing}
        defaultStart={creating ?? undefined}
      />
    </>
  );
}

function EventButton({ item, onOpen, compact = false }: { item: CalendarItem; onOpen: (i: CalendarItem) => void; compact?: boolean }) {
  return (
    <button
      type="button"
      onClick={() => onOpen(item)}
      className={cn(
        "w-full rounded-lg border border-indigo-200 bg-indigo-50 text-left text-indigo-900 transition hover:bg-indigo-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-100 dark:hover:bg-indigo-500/20",
        compact ? "px-2 py-1 text-xs" : "px-3 py-2 text-sm",
      )}
    >
      <span className="block font-medium tabular-nums">{timeOf(item.occurrence_starts_local)} · {item.title}</span>
      {!compact && (item.location || item.is_recurring) && (
        <span className="mt-0.5 flex flex-wrap gap-2 text-xs opacity-80">
          {item.location && <span>{item.location}</span>}
          {item.is_recurring && <span>Repeats</span>}
        </span>
      )}
    </button>
  );
}

function DayList({ items, onOpen, onNew, canManage }: { items: CalendarItem[]; onOpen: (i: CalendarItem) => void; onNew: () => void; canManage: boolean }) {
  if (items.length === 0) {
    return (
      <EmptyState
        icon="calendar"
        title="Nothing scheduled"
        description="This day is clear."
        action={canManage ? <Button size="sm" onClick={onNew}>Schedule something</Button> : undefined}
      />
    );
  }
  return (
    <ol className="flex flex-col gap-2">
      {items.map((item) => (
        <li key={`${item.event_id}-${item.occurrence_start}`}>
          <EventButton item={item} onOpen={onOpen} />
        </li>
      ))}
    </ol>
  );
}

function WeekGrid({ days, byDay, today, onOpen, onNew, canManage }: { days: string[]; byDay: Map<string, CalendarItem[]>; today: string; onOpen: (i: CalendarItem) => void; onNew: (day: string) => void; canManage: boolean }) {
  return (
    <div className="grid gap-3 md:grid-cols-7">
      {days.map((day) => {
        const list = byDay.get(day) ?? [];
        return (
          <section key={day} aria-label={formatYmd(day, { weekday: "long", day: "numeric", month: "short" })} className={cn("flex min-h-[10rem] flex-col gap-2 rounded-lg border p-2", day === today ? "border-indigo-400 dark:border-indigo-500" : "border-slate-200 dark:border-slate-800")}>
            <header className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase tracking-wide text-slate-500">{formatYmd(day, { weekday: "short" })}</span>
              <span className={cn("text-sm font-semibold", day === today ? "text-indigo-600 dark:text-indigo-300" : "text-slate-700 dark:text-slate-200")}>{formatYmd(day, { day: "numeric" })}</span>
            </header>
            {list.map((item) => (
              <EventButton key={`${item.event_id}-${item.occurrence_start}`} item={item} onOpen={onOpen} compact />
            ))}
            {canManage && (
              <button type="button" onClick={() => onNew(day)} className="mt-auto rounded-md py-1 text-xs text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:hover:bg-slate-800 dark:hover:text-slate-200">
                + Add
              </button>
            )}
          </section>
        );
      })}
    </div>
  );
}

function MonthGrid({ days, anchor, byDay, today, onOpen, onNew, canManage }: { days: string[]; anchor: string; byDay: Map<string, CalendarItem[]>; today: string; onOpen: (i: CalendarItem) => void; onNew: (day: string) => void; canManage: boolean }) {
  const month = ymdOf(startOfMonth(anchor)).slice(0, 7);
  return (
    <div className="overflow-x-auto">
      <div className="grid min-w-[42rem] grid-cols-7 gap-px overflow-hidden rounded-lg border border-slate-200 bg-slate-200 dark:border-slate-800 dark:bg-slate-800">
        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => (
          <div key={d} className="bg-slate-50 px-2 py-1.5 text-xs font-medium text-slate-500 dark:bg-navy-950 dark:text-slate-400">{d}</div>
        ))}
        {days.map((day) => {
          const list = byDay.get(day) ?? [];
          const inMonth = day.startsWith(month);
          return (
            <div key={day} className={cn("flex min-h-[6.5rem] flex-col gap-1 bg-white p-1.5 dark:bg-navy-900", !inMonth && "opacity-50")}>
              <div className="flex items-center justify-between">
                <span className={cn("text-xs font-semibold", day === today ? "rounded-full bg-indigo-600 px-1.5 text-white" : "text-slate-600 dark:text-slate-300")}>{formatYmd(day, { day: "numeric" })}</span>
                {canManage && (
                  <button type="button" onClick={() => onNew(day)} aria-label={`Add event on ${formatYmd(day, { day: "numeric", month: "short" })}`} className="text-xs text-slate-400 hover:text-slate-700 dark:hover:text-slate-200">+</button>
                )}
              </div>
              {list.slice(0, MONTH_CHIPS).map((item) => (
                <EventButton key={`${item.event_id}-${item.occurrence_start}`} item={item} onOpen={onOpen} compact />
              ))}
              {list.length > MONTH_CHIPS && <span className="text-xs text-slate-500">+{list.length - MONTH_CHIPS} more</span>}
            </div>
          );
        })}
      </div>
    </div>
  );
}

