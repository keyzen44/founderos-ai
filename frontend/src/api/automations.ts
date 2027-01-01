import { api } from "./client";

export type RunStatus = "running" | "succeeded" | "failed";

export interface AutomationRun {
  id: number;
  trigger: "schedule" | "manual" | "retry";
  status: RunStatus;
  started_at: string | null;
  finished_at: string | null;
  created_count: number;
  error: string | null;
  retry_of_id: number | null;
}

export interface Automation {
  key: string;
  label: string;
  description: string;
  schedule: "hourly" | "daily" | "weekly";
  hour_utc: number | null;
  enabled: boolean;
  last_run: AutomationRun | null;
}

export const automationsApi = {
  list: () => api.get<{ data: { items: Automation[] } }>("/automations").then((r) => r.data.items),
  update: (key: string, patch: { enabled?: boolean; hour_utc?: number }) =>
    api.patch<{ data: { automation: Automation } }>(`/automations/${key}`, patch).then((r) => r.data.automation),
  executions: (key: string) =>
    api.get<{ data: { items: AutomationRun[] } }>(`/automations/${key}/executions`).then((r) => r.data.items),
  run: (key: string) => api.post<{ data: { execution: AutomationRun } }>(`/automations/${key}/run`).then((r) => r.data.execution),
  retry: (runId: number) =>
    api.post<{ data: { execution: AutomationRun } }>(`/automations/executions/${runId}/retry`).then((r) => r.data.execution),
};
