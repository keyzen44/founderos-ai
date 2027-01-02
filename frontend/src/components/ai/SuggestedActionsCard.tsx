import { useEffect, useState } from "react";

import { proposalsApi, type AIProposal } from "../../api/ai";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { useToast } from "../ui/Toast";
import { describeError } from "../../lib/formErrors";

const FIELD_LABELS: Record<string, string> = {
  title: "Title",
  description: "Details",
  priority: "Priority",
  due_at: "Due",
  status: "Status",
};

/** The server returns references such as "task:8" or "event:3". Show them as plain sentences. */
export function resultMessage(result: string): string {
  const match = /^(task|event):(\d+)$/.exec(result);
  if (!match) return result || "Done.";
  return `${match[1] === "task" ? "Task" : "Event"} #${match[2]} was created.`;
}

/** Actions the assistant suggested. Nothing runs until the user presses Confirm. */
export function SuggestedActionsCard({ reloadKey = 0, onDecided }: { reloadKey?: number; onDecided?: () => void }) {
  const { notify } = useToast();
  const [items, setItems] = useState<AIProposal[] | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    proposalsApi
      .list()
      .then((list) => active && setItems(list))
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [reloadKey]);

  // Nothing pending and nothing wrong: the card stays out of the way.
  if (items !== null && items.length === 0 && !error) return null;

  const decide = async (proposal: AIProposal, action: "confirm" | "reject") => {
    setBusyId(proposal.id);
    try {
      const updated = action === "confirm" ? await proposalsApi.confirm(proposal.id) : await proposalsApi.reject(proposal.id);
      setItems((cur) => (cur ?? []).filter((p) => p.id !== proposal.id));
      onDecided?.();
      if (action === "confirm") {
        const done = updated.status === "confirmed";
        notify({ tone: done ? "success" : "danger", title: done ? "Suggestion confirmed" : "Could not complete", message: done ? resultMessage(updated.result) : updated.result });
      }
    } catch (err) {
      notify({ tone: "danger", title: "Could not update this suggestion", message: describeError(err) });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <Card title="Suggested actions" description="The assistant only suggests. Nothing is created until you confirm it.">
      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      <ul className="flex flex-col gap-4">
        {(items ?? []).map((p) => (
          <li key={p.id} className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
            <div className="flex items-center justify-between gap-2">
              <p className="font-medium text-slate-900 dark:text-white">{p.label}</p>
              <Badge tone="indigo">Awaiting you</Badge>
            </div>
            <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
              {Object.entries(p.details)
                .filter(([, v]) => v !== "" && v !== null && v !== undefined)
                .map(([k, v]) => (
                  <div key={k} className="contents">
                    <dt className="text-slate-500">{FIELD_LABELS[k] ?? k}</dt>
                    <dd className="text-slate-800 dark:text-slate-100">{String(v)}</dd>
                  </div>
                ))}
            </dl>
            <div className="mt-3 flex justify-end gap-2">
              <Button variant="ghost" size="sm" disabled={busyId === p.id} onClick={() => void decide(p, "reject")}>Dismiss</Button>
              <Button size="sm" loading={busyId === p.id} onClick={() => void decide(p, "confirm")}>Confirm</Button>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
