import { api } from "./client";

export interface AIStatus {
  provider: string;
  model: string;
  base_url: string;
  state: "connected" | "unavailable";
  reason: string;
  models: string[];
  model_installed: boolean;
  setup_steps: string[];
  features_depending_on_ai: string[];
}

export const aiApi = {
  status: () => api.get<{ data: AIStatus }>("/ai/status").then((r) => r.data),
  history: () => api.get<{ data: { items: AIHistoryItem[] } }>("/ai/history").then((r) => r.data.items),
};

/** One line of the assistant history. Never contains prompts, model output or suggested text. */
export interface AIHistoryItem {
  id: string;
  kind: "run" | "suggestion";
  label: string;
  outcome: string;
  tone: "neutral" | "indigo" | "success" | "warning" | "danger";
  detail: string;
  created_at: string | null;
}

export interface AIProposal {
  id: number;
  action: string;
  label: string;
  details: Record<string, unknown>;
  status: "pending" | "confirmed" | "rejected" | "failed";
  result: string;
  created_at: string | null;
}

export const proposalsApi = {
  list: () => api.get<{ data: { items: AIProposal[] } }>("/ai/proposals").then((r) => r.data.items),
  confirm: (id: number) => api.post<{ data: { proposal: AIProposal } }>(`/ai/proposals/${id}/confirm`).then((r) => r.data.proposal),
  reject: (id: number) => api.post<{ data: { proposal: AIProposal } }>(`/ai/proposals/${id}/reject`).then((r) => r.data.proposal),
};

export type AIProviderName = "ollama" | "bundled" | "none";

export interface AISettingsView {
  provider: AIProviderName;
  model: string;
  base_url: string;
  timeout_seconds: number;
  source: string;
  providers: string[];
  can_edit: boolean;
}

export type AISettingsInput = {
  provider: AIProviderName;
  model: string;
  base_url: string;
  timeout_seconds: number;
};

export const aiSettingsApi = {
  get: () => api.get<{ data: AISettingsView }>("/ai/settings").then((r) => r.data),
  update: (input: AISettingsInput) =>
    api.put<{ data: AISettingsView }>("/ai/settings", input).then((r) => r.data),
};

export type AssistResult =
  | { status: "completed"; proposals: AIProposal[] }
  | { status: "unavailable"; reason: string; code?: string };

/** Suggestions only. Each one becomes a proposal that needs confirmation before anything is saved. */
export const assistApi = {
  tasks: (goal: string) => api.post<{ data: AssistResult }>("/ai/assist/tasks", { goal }).then((r) => r.data),
  calendar: (request: string) => api.post<{ data: AssistResult }>("/ai/assist/calendar", { request }).then((r) => r.data),
  researchSummary: (reportId: number) =>
    api
      .post<{ data: { status: "completed"; data: string } | { status: "unavailable"; reason: string; code?: string } }>(
        `/ai/research/${reportId}/summary`,
      )
      .then((r) => r.data),
};
