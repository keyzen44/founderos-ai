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
};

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
