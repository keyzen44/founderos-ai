import { useCallback, useEffect, useState } from "react";

import { api, ApiError, type HealthResponse } from "../../api/client";
import { Badge } from "../../components/ui/Badge";
import { Card } from "../../components/ui/Card";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { PageHeader } from "../../components/shared/PageHeader";
import { NAV_ITEMS } from "../../lib/navigation";

type HealthState =
  | { status: "loading" }
  | { status: "ok"; data: HealthResponse["data"] }
  | { status: "error"; message: string };

/**
 * Stage 1 dashboard shell. The only live data is the backend connection status
 * and module readiness derived from the navigation config. Business widgets
 * (meetings, tasks, approvals) are added in Stage 3 from real records.
 */
export default function DashboardPage() {
  const [health, setHealth] = useState<HealthState>({ status: "loading" });

  const checkHealth = useCallback(() => {
    setHealth({ status: "loading" });
    api
      .get<HealthResponse>("/health")
      .then((res) => setHealth({ status: "ok", data: res.data }))
      .catch((err: unknown) => {
        const message = err instanceof ApiError ? err.message : "The backend could not be reached.";
        setHealth({ status: "error", message });
      });
  }, []);

  useEffect(() => {
    let active = true;
    api
      .get<HealthResponse>("/health")
      .then((res) => active && setHealth({ status: "ok", data: res.data }))
      .catch((err: unknown) => {
        if (!active) return;
        const message = err instanceof ApiError ? err.message : "The backend could not be reached.";
        setHealth({ status: "error", message });
      });
    return () => {
      active = false;
    };
  }, []);

  const readyModules = NAV_ITEMS.filter((i) => i.implemented).length;

  return (
    <>
      <PageHeader
        eyebrow="Overview"
        title="Dashboard"
        description="Your founder overview. Live records appear here as each module is delivered."
      />

      <div className="grid gap-5 md:grid-cols-2">
        <Card title="Backend connection" description="Live check against the FastAPI service.">
          {health.status === "loading" && <LoadingState label="Checking the backend…" />}
          {health.status === "error" && <ErrorState title="Backend unavailable" message={health.message} onRetry={checkHealth} />}
          {health.status === "ok" && (
            <dl className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <dt className="text-slate-500 dark:text-slate-400">Status</dt>
                <dd className="mt-1"><Badge tone="success">Connected</Badge></dd>
              </div>
              <div>
                <dt className="text-slate-500 dark:text-slate-400">Environment</dt>
                <dd className="mt-1 font-medium capitalize text-slate-900 dark:text-slate-100">{health.data.environment}</dd>
              </div>
              <div>
                <dt className="text-slate-500 dark:text-slate-400">Application</dt>
                <dd className="mt-1 font-medium text-slate-900 dark:text-slate-100">{health.data.app}</dd>
              </div>
              <div>
                <dt className="text-slate-500 dark:text-slate-400">Version</dt>
                <dd className="mt-1 font-medium text-slate-900 dark:text-slate-100">{health.data.version}</dd>
              </div>
            </dl>
          )}
        </Card>

        <Card title="Module readiness" description="Working modules compared with the full list.">
          <p className="text-3xl font-semibold text-slate-900 dark:text-white">
            {readyModules}
            <span className="text-base font-normal text-slate-500"> of {NAV_ITEMS.length} ready</span>
          </p>
          <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
            The remaining modules are visible in the sidebar and show their planned stage.
          </p>
        </Card>
      </div>

      <div className="mt-5">
        <Card title="Attention required" description="Overdue tasks, pending approvals and stakeholder requests.">
          <EmptyState
            icon="approvals"
            title="Nothing to show yet"
            description="Items needing your attention will appear here once tasks, approvals and requests are saved in the system (Stages 3–9)."
          />
        </Card>
      </div>
    </>
  );
}
