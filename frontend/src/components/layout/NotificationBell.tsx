import { useCallback, useEffect, useState } from "react";

import { notificationsApi, type AppNotification } from "../../api/notifications";
import { describeError } from "../../lib/formErrors";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Icon } from "../ui/Icon";
import { Popover } from "../ui/Popover";
import { LoadingState } from "../ui/Spinner";
import { ErrorState } from "../ui/States";

const UNREAD_REFRESH_MS = 60_000;

/** Bell with the real unread count. The list loads when the panel opens. */
export function NotificationBell() {
  const [unread, setUnread] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    const load = () =>
      notificationsApi
        .unreadCount()
        .then((n) => active && setUnread(n))
        .catch(() => undefined);
    load();
    const timer = window.setInterval(load, UNREAD_REFRESH_MS);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  return (
    <Popover
      label="Notifications"
      align="right"
      panelClassName="w-80"
      triggerClassName="relative flex h-9 w-9 items-center justify-center rounded-lg text-slate-600 transition-colors hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-slate-300 dark:hover:bg-slate-800"
      trigger={
        <>
          <Icon name="bell" className="h-5 w-5" />
          {unread !== null && unread > 0 && (
            <span aria-label={`${unread} unread`} className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-indigo-600 px-1 text-[10px] font-semibold text-white">
              {unread > 99 ? "99+" : unread}
            </span>
          )}
        </>
      }
    >
      {() => <NotificationList onChanged={setUnread} />}
    </Popover>
  );
}

const PRIORITY_TONE = { low: "neutral", normal: "info", high: "warning", urgent: "danger" } as const;

function NotificationList({ onChanged }: { onChanged: (n: number) => void }) {
  const [items, setItems] = useState<AppNotification[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [urgentOnly, setUrgentOnly] = useState(false);

  const load = useCallback(() => {
    setError(null);
    notificationsApi
      .list({ minPriority: urgentOnly ? "high" : undefined })
      .then((data) => {
        setItems(data.items);
        onChanged(data.unread_count);
      })
      .catch((err) => setError(describeError(err)));
  }, [onChanged, urgentOnly]);

  useEffect(() => {
    load();
  }, [load]);

  const open = async (item: AppNotification) => {
    if (!item.read) {
      try {
        const updated = await notificationsApi.markRead(item.id);
        setItems((list) => list?.map((n) => (n.id === item.id ? updated : n)) ?? null);
        onChanged(await notificationsApi.unreadCount());
      } catch (err) {
        setError(describeError(err));
      }
    }
    // Only in-app paths: a link from the server must never send the user to another site.
    if (item.link && item.link.startsWith("/") && !item.link.startsWith("//")) window.location.assign(item.link);
  };

  const markAll = async () => {
    setBusy(true);
    try {
      await notificationsApi.markAllRead();
      load();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const hasUnread = items?.some((n) => !n.read) ?? false;

  return (
    <div className="p-3">
      <div className="flex items-center justify-between px-1">
        <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">Notifications</p>
        {hasUnread && (
          <Button size="sm" variant="ghost" onClick={() => void markAll()} loading={busy}>
            Mark all read
          </Button>
        )}
      </div>
      <div className="mt-2 flex gap-2" role="group" aria-label="Filter by priority">
        <Button size="sm" variant={urgentOnly ? "secondary" : "primary"} aria-pressed={!urgentOnly} onClick={() => setUrgentOnly(false)}>
          All
        </Button>
        <Button size="sm" variant={urgentOnly ? "primary" : "secondary"} aria-pressed={urgentOnly} onClick={() => setUrgentOnly(true)}>
          High and urgent
        </Button>
      </div>
      <div className="mt-2">
        {error && <ErrorState message={error} onRetry={load} />}
        {!error && items === null && <LoadingState label="Loading notifications" />}
        {items !== null && items.length === 0 && (
          <div className="mt-2 flex flex-col items-center rounded-lg border border-dashed border-slate-300 px-4 py-8 text-center dark:border-slate-700">
            <Icon name="bell" className="h-6 w-6 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-slate-700 dark:text-slate-200">No notifications</p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Reminders and alerts will appear here.</p>
          </div>
        )}
        {items !== null && items.length > 0 && (
          <ul className="flex max-h-80 flex-col gap-1 overflow-y-auto">
            {items.map((n) => (
              <li key={n.id}>
                <button
                  type="button"
                  onClick={() => void open(n)}
                  className={`flex w-full flex-col gap-1 rounded-lg px-2 py-2 text-left hover:bg-slate-50 dark:hover:bg-slate-800/60 ${n.read ? "opacity-70" : ""}`}
                >
                  <span className="flex items-center gap-2">
                    {!n.read && <span aria-hidden className="h-2 w-2 rounded-full bg-indigo-600" />}
                    <span className="text-sm font-medium text-slate-900 dark:text-slate-100">{n.title}</span>
                    {(n.priority === "high" || n.priority === "urgent") && <Badge tone={PRIORITY_TONE[n.priority]}>{n.priority}</Badge>}
                  </span>
                  {n.body && <span className="text-xs text-slate-500 dark:text-slate-400">{n.body}</span>}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
