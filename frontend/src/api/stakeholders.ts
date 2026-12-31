import { api } from "./client";

export type Category = "investor" | "customer" | "partner" | "supplier" | "advisor" | "team" | "media" | "other";
export type Channel = "email" | "call" | "meeting" | "message" | "other";
export type RequestStatus = "open" | "awaiting_response" | "responded" | "closed";
export type ProjectStatus = "active" | "paused" | "closed";

export const CATEGORY_LABELS: Record<Category, string> = {
  investor: "Investor",
  customer: "Customer",
  partner: "Partner",
  supplier: "Supplier",
  advisor: "Advisor",
  team: "Team",
  media: "Media",
  other: "Other",
};

export const REQUEST_STATUS_LABELS: Record<RequestStatus, string> = {
  open: "Open",
  awaiting_response: "Awaiting response",
  responded: "Responded",
  closed: "Closed",
};

export interface Project {
  id: number;
  name: string;
  description: string;
  status: ProjectStatus;
}

export interface Stakeholder {
  id: number;
  name: string;
  organization: string;
  role_title: string;
  email: string;
  category: Category;
  project: { id: number; name: string } | null;
  owner: { id: number; full_name: string } | null;
  last_contact_at: string | null;
  is_active: boolean;
}

export type StakeholderInput = {
  name: string;
  organization?: string;
  role_title?: string;
  email?: string;
  category?: Category;
  project_id?: number | null;
  owner_id?: number | null;
};

export interface SRequest {
  id: number;
  stakeholder: { id: number; name: string };
  title: string;
  description: string;
  direction: "incoming" | "outgoing";
  status: RequestStatus;
  due_at: string | null;
  due_local: string | null;
  is_overdue: boolean;
  assignee: { id: number; full_name: string } | null;
  response: string;
  responded_at: string | null;
}

export interface TimelineEvent {
  kind: string;
  at: string | null;
  text: string;
  actor: string | null;
}

export interface AttentionItem {
  kind: string;
  severity: "high" | "medium" | "low";
  message: string;
  entity_type: string;
  entity_id: number;
}

export const stakeholdersApi = {
  list: (params: { q?: string; category?: string }) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.category) qs.set("category", params.category);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: { items: Stakeholder[] } }>(`/stakeholders${suffix}`).then((r) => r.data.items);
  },
  create: (input: StakeholderInput) =>
    api.post<{ data: { stakeholder: Stakeholder } }>("/stakeholders", input).then((r) => r.data.stakeholder),
  update: (id: number, patch: Partial<StakeholderInput> & { is_active?: boolean }) =>
    api.patch<{ data: { stakeholder: Stakeholder } }>(`/stakeholders/${id}`, patch).then((r) => r.data.stakeholder),
  remove: (id: number) => api.delete<{ data: { status: string } }>(`/stakeholders/${id}`),
  addNote: (id: number, body: string) => api.post(`/stakeholders/${id}/notes`, { body }),
  addCommunication: (id: number, input: { channel: Channel; summary: string; occurred_at?: string }) =>
    api.post(`/stakeholders/${id}/communications`, input),
  timeline: (id: number) => api.get<{ data: { items: TimelineEvent[] } }>(`/stakeholders/${id}/timeline`).then((r) => r.data.items),
  addRequest: (id: number, input: { title: string; description?: string; direction: "incoming" | "outgoing"; due_at?: string | null; assignee_id?: number | null }) =>
    api.post<{ data: { request: SRequest } }>(`/stakeholders/${id}/requests`, input).then((r) => r.data.request),
  requests: (params: { status?: string; mine?: boolean }) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    if (params.mine) qs.set("mine", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: { items: SRequest[] } }>(`/stakeholder-requests${suffix}`).then((r) => r.data.items);
  },
  respond: (requestId: number, response: string) =>
    api.post<{ data: { request: SRequest } }>(`/stakeholder-requests/${requestId}/respond`, { response }).then((r) => r.data.request),
  updateRequest: (requestId: number, patch: Partial<{ status: RequestStatus; due_at: string | null; assignee_id: number | null }>) =>
    api.patch<{ data: { request: SRequest } }>(`/stakeholder-requests/${requestId}`, patch).then((r) => r.data.request),
  projects: () => api.get<{ data: { items: Project[] } }>("/projects").then((r) => r.data.items),
  createProject: (input: { name: string; description?: string }) =>
    api.post<{ data: { project: Project } }>("/projects", input).then((r) => r.data.project),
  attention: () =>
    api.get<{ data: { items: AttentionItem[]; counts: Record<string, number>; total: number } }>("/attention").then((r) => r.data),
};
