import { api } from "./client";

export type ApprovalStatus = "pending" | "approved" | "rejected";

export interface Approval {
  id: number;
  type: string;
  type_label: string;
  status: ApprovalStatus;
  title: string;
  summary: string;
  requester: string | null;
  approver: string | null;
  requested_at: string | null;
  decided_at: string | null;
  decision_comment: string | null;
}

export interface ApprovalEvent {
  id: number;
  kind: "submitted" | "approved" | "rejected" | "comment";
  body: string;
  actor: string | null;
  created_at: string | null;
}

export const approvalsApi = {
  types: () => api.get<{ data: { types: { value: string; label: string }[] } }>("/approvals/types").then((r) => r.data.types),
  list: (status?: ApprovalStatus) =>
    api
      .get<{ data: { items: Approval[] } }>(`/approvals${status ? `?status=${status}` : ""}`)
      .then((r) => r.data.items),
  get: (id: number) => api.get<{ data: { approval: Approval } }>(`/approvals/${id}`).then((r) => r.data.approval),
  submit: (input: {
    approval_type: string;
    title: string;
    summary: string;
    target_type?: "meeting" | "document";
    target_id?: number;
    changes?: Record<string, string>;
  }) =>
    api.post<{ data: { approval: Approval } }>("/approvals", input).then((r) => r.data.approval),
  decide: (id: number, decision: "approved" | "rejected", comment: string) =>
    api
      .post<{ data: { approval: Approval } }>(`/approvals/${id}/decision`, { decision, comment })
      .then((r) => r.data.approval),
  comment: (id: number, body: string) =>
    api.post<{ data: { event: ApprovalEvent } }>(`/approvals/${id}/comments`, { body }).then((r) => r.data.event),
  history: (id: number) => api.get<{ data: { items: ApprovalEvent[] } }>(`/approvals/${id}/history`).then((r) => r.data.items),
};
