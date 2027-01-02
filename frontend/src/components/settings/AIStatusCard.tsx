import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { aiApi, type AIStatus } from "../../api/ai";
import { AISettingsForm } from "./AISettingsForm";
import { Alert } from "../ui/Alert";
import { Badge } from "../ui/Badge";
import { Card } from "../ui/Card";
import { Button } from "../ui/Button";
import { LoadingState } from "../ui/Spinner";
import { ErrorState } from "../ui/States";
import { describeError } from "../../lib/formErrors";

/** Shows whether the local AI model is reachable, and how to set it up. Never shows secrets. */
export function AIStatusCard({ showSettings = true }: { showSettings?: boolean }) {
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    aiApi
      .status()
      .then((s) => active && setStatus(s))
      .catch((err) => active && setError(describeError(err)))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [reloadKey]);

  return (
    <Card
      title="AI assistant"
      description="The assistant runs on a local model. The rest of FounderOS AI keeps working when it is offline."
      actions={<Button variant="secondary" size="sm" onClick={() => setReloadKey((k) => k + 1)} loading={loading}>Check again</Button>}
    >
      {loading && !status && <LoadingState label="Checking the assistant" />}
      {error && <ErrorState message={error} />}
      {status && (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span className="text-slate-500">Status</span>
            {status.state === "connected" ? <Badge tone="success">Connected</Badge> : <Badge tone="warning">Unavailable</Badge>}
            <span className="text-slate-500">Provider</span>
            <span className="font-medium text-slate-800 dark:text-slate-100">{status.provider}</span>
            {status.model && (
              <>
                <span className="text-slate-500">Model</span>
                <span className="font-medium text-slate-800 dark:text-slate-100">{status.model}</span>
              </>
            )}
          </div>
          {status.reason && <Alert tone="info" title="Why">{status.reason}</Alert>}
          <div>
            <p className="mb-2 text-sm font-medium text-slate-800 dark:text-slate-100">Setup</p>
            <ol className="list-decimal space-y-1 pl-5 text-sm text-slate-600 dark:text-slate-300">
              {status.setup_steps.map((step) => <li key={step}>{step}</li>)}
            </ol>
          </div>
          <div>
            <p className="mb-2 text-sm font-medium text-slate-800 dark:text-slate-100">Features that need the assistant</p>
            <ul className="flex flex-wrap gap-2">
              {status.features_depending_on_ai.map((f) => <li key={f}><Badge>{f}</Badge></li>)}
            </ul>
          </div>
        </div>
      )}
      {showSettings ? (
        <div className="mt-6 border-t border-slate-200 pt-6 dark:border-slate-700">
          <p className="mb-3 text-sm font-medium text-slate-800 dark:text-slate-100">Model settings</p>
          <AISettingsForm onSaved={() => setReloadKey((k) => k + 1)} />
        </div>
      ) : (
        <p className="mt-6 border-t border-slate-200 pt-4 text-sm text-slate-600 dark:border-slate-700 dark:text-slate-300">
          To change the model or address, open <Link to="/app/settings" className="font-medium text-indigo-600 hover:underline dark:text-indigo-400">Settings</Link>.
        </p>
      )}
    </Card>
  );
}
