import { useEffect, useState } from "react";

import { aiApi, type AIHistoryItem } from "../../api/ai";
import { describeError } from "../../lib/formErrors";
import { Badge } from "../ui/Badge";
import { Card } from "../ui/Card";
import { EmptyState } from "../ui/States";

const KIND_LABELS: Record<AIHistoryItem["kind"], string> = { run: "Ran", suggestion: "Suggestion" };

function when(iso: string | null): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** The user's own assistant history and what came of each suggestion. Refreshes when reloadKey changes. */
export function AssistHistoryCard({ reloadKey = 0 }: { reloadKey?: number }) {
  const [items, setItems] = useState<AIHistoryItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    aiApi
      .history()
      .then((list) => {
        if (!active) return;
        setItems(list);
        setError(null);
      })
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [reloadKey]);

  return (
    <Card title="History" description="Your recent assistant runs and what happened to each suggestion. Prompts and suggested text are not kept here.">
      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {items !== null && items.length === 0 && !error && (
        <EmptyState title="Nothing yet" description="Runs and suggestions you make with the assistant will appear here." />
      )}
      {items !== null && items.length > 0 && (
        <ol className="flex flex-col divide-y divide-slate-200 dark:divide-slate-800" aria-label="Assistant history">
          {items.map((item) => (
            <li key={item.id} className="flex flex-col gap-1 py-3 first:pt-0 last:pb-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-slate-500">{KIND_LABELS[item.kind]}</span>
                <span className="font-medium text-slate-900 dark:text-white">{item.label}</span>
                <Badge tone={item.tone}>{item.outcome}</Badge>
              </div>
              {item.detail && <p className="text-sm text-slate-600 dark:text-slate-300">{item.detail}</p>}
              <time dateTime={item.created_at ?? undefined} className="text-xs text-slate-500">{when(item.created_at)}</time>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
