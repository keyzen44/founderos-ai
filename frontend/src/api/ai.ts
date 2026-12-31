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
