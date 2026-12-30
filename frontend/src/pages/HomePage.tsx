import { useEffect, useState } from "react";

import { api, ApiError, type HealthResponse } from "../api/client";

type HealthState =
  | { kind: "loading" }
  | { kind: "ok"; data: HealthResponse["data"] }
  | { kind: "error"; message: string };

export default function HomePage() {
  const [health, setHealth] = useState<HealthState>({ kind: "loading" });

  useEffect(() => {
    let active = true;
    api
      .get<HealthResponse>("/health")
      .then((res) => {
        if (active) setHealth({ kind: "ok", data: res.data });
      })
      .catch((err) => {
        if (!active) return;
        const message =
          err instanceof ApiError ? err.message : "Unable to reach the backend.";
        setHealth({ kind: "error", message });
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen flex items-center justify-center px-6">
      <div className="card max-w-xl w-full p-8">
        <p className="text-xs font-semibold uppercase tracking-widest text-indigo-500">
          FounderOS AI
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">
          Executive operating system
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-400">
          Architecture established. Functional modules are being delivered in
          staged prompts. See the project documentation for the current status.
        </p>

        <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm dark:border-slate-800 dark:bg-slate-950">
          <p className="font-medium text-slate-700 dark:text-slate-300">
            Backend connection
          </p>
          {health.kind === "loading" && (
            <p className="mt-1 text-slate-500">Checking…</p>
          )}
          {health.kind === "ok" && (
            <p className="mt-1 text-emerald-600">
              Connected — {health.data.app} v{health.data.version} (
              {health.data.environment})
            </p>
          )}
          {health.kind === "error" && (
            <p className="mt-1 text-rose-600">{health.message}</p>
          )}
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          <a className="btn-primary" href="https://github.com/keyzen44/founderos-ai#readme">
            Project documentation
          </a>
        </div>
      </div>
    </div>
  );
}
