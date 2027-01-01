import { useEffect, useState } from "react";

import { notificationPreferencesApi, type NotificationPreference } from "../../api/notifications";
import { Alert } from "../ui/Alert";
import { Card } from "../ui/Card";
import { LoadingState } from "../ui/Spinner";
import { ErrorState } from "../ui/States";
import { describeError } from "../../lib/formErrors";

/** Per-user switches for in-app notifications. Email alerts are not built yet, so this covers in-app only. */
export function NotificationPreferencesCard() {
  const [items, setItems] = useState<NotificationPreference[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState<string | null>(null);

  const load = () => {
    setError(null);
    notificationPreferencesApi.list().then(setItems).catch((err) => setError(describeError(err)));
  };

  useEffect(() => {
    load();
  }, []);

  const toggle = async (kind: string, enabled: boolean) => {
    // Show the change at once; roll it back if the server refuses it.
    const previous = items;
    setItems((list) => list?.map((p) => (p.kind === kind ? { ...p, enabled } : p)) ?? null);
    setSaving(kind);
    setError(null);
    try {
      setItems(await notificationPreferencesApi.update({ [kind]: enabled }));
    } catch (err) {
      setItems(previous);
      setError(describeError(err));
    } finally {
      setSaving(null);
    }
  };

  return (
    <Card title="Notifications" description="Choose which in-app alerts you receive. Changes apply to new alerts.">
      {error && <div className="mb-4"><ErrorState message={error} onRetry={load} /></div>}
      {!error && items === null && <LoadingState label="Loading preferences" />}
      {items !== null && (
        <ul className="flex flex-col divide-y divide-slate-100 dark:divide-slate-800">
          {items.map((p) => (
            <li key={p.kind} className="flex items-center justify-between gap-4 py-3">
              <label htmlFor={`pref-${p.kind}`} className="text-sm font-medium text-slate-800 dark:text-slate-100">
                {p.label}
              </label>
              <input
                id={`pref-${p.kind}`}
                type="checkbox"
                className="h-4 w-4 accent-indigo-600"
                checked={p.enabled}
                disabled={saving === p.kind}
                onChange={(e) => void toggle(p.kind, e.target.checked)}
              />
            </li>
          ))}
        </ul>
      )}
      <div className="mt-4">
        <Alert tone="info" title="Email alerts">Email delivery is not set up yet. These switches only control in-app alerts.</Alert>
      </div>
    </Card>
  );
}
