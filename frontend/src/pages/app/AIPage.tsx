import { useState } from "react";

import { SuggestedActionsCard } from "../../components/ai/SuggestedActionsCard";
import { AssistRequestsCard } from "../../components/ai/AssistRequestsCard";
import { AIStatusCard } from "../../components/settings/AIStatusCard";
import { PageHeader } from "../../components/shared/PageHeader";
import { Card } from "../../components/ui/Card";
import { useAuth } from "../../lib/AuthContext";
import { getNavItem } from "../../lib/navigation";

/** The AI Assistant module: ask for suggestions, confirm them, and see whether the local model is reachable. */
export default function AIPage() {
  const { hasPermission } = useAuth();
  const item = getNavItem("ai");
  const [suggestionsKey, setSuggestionsKey] = useState(0);

  return (
    <>
      <PageHeader eyebrow={`Stage ${item.stage}`} title={item.label} description={item.summary} />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-6">
          <AssistRequestsCard
            onQueued={() => setSuggestionsKey((k) => k + 1)}
            canTasks={hasPermission("tasks:manage")}
            canCalendar={hasPermission("calendar:manage")}
          />
          <SuggestedActionsCard reloadKey={suggestionsKey} />
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          <AIStatusCard showSettings={false} />
          <Card title="What the assistant does" description="It suggests. Nothing is saved until you confirm it.">
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700 dark:text-slate-300">
              {item.capabilities.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </>
  );
}
