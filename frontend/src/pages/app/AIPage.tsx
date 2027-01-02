import { useEffect, useState } from "react";

import { aiApi, type AIStatus } from "../../api/ai";
import { SuggestedActionsCard } from "../../components/ai/SuggestedActionsCard";
import { AssistRequestsCard } from "../../components/ai/AssistRequestsCard";
import { AssistHistoryCard } from "../../components/ai/AssistHistoryCard";
import { AIStatusCard } from "../../components/settings/AIStatusCard";
import { Icon, type IconName } from "../../components/ui/Icon";
import { useAuth } from "../../lib/AuthContext";
import { getNavItem } from "../../lib/navigation";

/** Icons for the capability tiles, in the same order as the module's capability list. */
const CAPABILITY_ICONS: IconName[] = ["document", "monitor", "approvals", "tasks"];

/** The AI Assistant module: ask for suggestions, confirm them, and see whether the local model is reachable. */
export default function AIPage() {
  const { hasPermission } = useAuth();
  const item = getNavItem("ai");
  const [suggestionsKey, setSuggestionsKey] = useState(0);
  const [historyKey, setHistoryKey] = useState(0);
  const bumpHistory = () => setHistoryKey((k) => k + 1);
  const [status, setStatus] = useState<AIStatus | null>(null);

  useEffect(() => {
    let active = true;
    aiApi
      .status()
      .then((s) => active && setStatus(s))
      .catch(() => active && setStatus(null));
    return () => {
      active = false;
    };
  }, []);

  const connected = status?.state === "connected";

  return (
    <>
      <section className="relative mb-6 overflow-hidden rounded-2xl bg-gradient-to-br from-navy-900 via-navy-800 to-indigo-700 p-6 text-white shadow-lift sm:p-8">
        <div aria-hidden="true" className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-indigo-400/20 blur-3xl" />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-start lg:justify-between">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-widest text-indigo-200">Stage {item.stage}</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{item.label}</h1>
            <p className="mt-3 text-base text-indigo-100/90">{item.summary}</p>
          </div>
          <div
            role="status"
            className="inline-flex shrink-0 items-center gap-2 self-start rounded-full bg-white/10 px-3.5 py-1.5 text-sm ring-1 ring-inset ring-white/20 backdrop-blur"
          >
            <span aria-hidden="true" className={`h-2 w-2 rounded-full ${connected ? "bg-emerald-400" : "bg-amber-300"}`} />
            {status === null
              ? "Checking the model…"
              : connected
                ? `Connected${status.model ? ` · ${status.model}` : ""}`
                : "Model offline · the rest of the app works"}
          </div>
        </div>

        <ul className="relative mt-8 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {item.capabilities.map((c, i) => (
            <li key={c} className="flex items-start gap-3 rounded-xl bg-white/5 p-4 ring-1 ring-inset ring-white/10">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white/10 text-indigo-100">
                <Icon name={CAPABILITY_ICONS[i] ?? "ai"} className="h-4 w-4" />
              </span>
              <span className="text-sm leading-snug text-indigo-50">{c}</span>
            </li>
          ))}
        </ul>
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-6">
          <AssistRequestsCard
            onQueued={() => {
              setSuggestionsKey((k) => k + 1);
              bumpHistory();
            }}
            canTasks={hasPermission("tasks:manage")}
            canCalendar={hasPermission("calendar:manage")}
          />
          <SuggestedActionsCard reloadKey={suggestionsKey} onDecided={bumpHistory} />
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          <AIStatusCard showSettings={false} />
          <AssistHistoryCard reloadKey={historyKey} />
        </div>
      </div>
    </>
  );
}
