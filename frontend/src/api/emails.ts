import { api } from "./client";

export type EmailKind =
  | "follow_up" | "reminder" | "invitation" | "rescheduling" | "escalation"
  | "introduction" | "thank_you" | "decline" | "status_update";
export type EmailTone = "formal" | "friendly" | "concise" | "warm" | "direct" | "persuasive";
export type EmailStatus = "draft" | "confirmed";

export interface EmailKindInfo {
  key: EmailKind;
  label: string;
  required: string[];
}

export interface EmailCatalogue {
  kinds: EmailKindInfo[];
  tones: EmailTone[];
  field_labels: Record<string, string>;
}

export interface EmailVersion {
  version_no: number;
  subject: string;
  tone: EmailTone;
  note: string;
  created_at: string | null;
}

export interface EmailDraft {
  id: number;
  kind: EmailKind;
  kind_label: string;
  tone: EmailTone;
  subject: string;
  recipient: string;
  body: string;
  fields: Record<string, string>;
  status: EmailStatus;
  author: { id: number; full_name: string } | null;
  confirmed_at: string | null;
  updated_at: string | null;
  versions: EmailVersion[];
  send_status: "not_sent_by_app";
  send_note: string;
  ai_actions: { key: string; label: string; status: "available"; reason: string }[];
}

export type EmailDraftInput = {
  kind: EmailKind;
  tone: EmailTone;
  recipient: string;
  fields: Record<string, string>;
};

export const emailsApi = {
  catalogue: () => api.get<{ data: EmailCatalogue }>("/emails/catalogue").then((r) => r.data),

  list: (filters: { status?: string }) => {
    const qs = new URLSearchParams();
    if (filters.status) qs.set("status", filters.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: { items: EmailDraft[] } }>(`/emails${suffix}`).then((r) => r.data.items);
  },

  create: (input: EmailDraftInput) => api.post<{ data: { draft: EmailDraft } }>("/emails", input).then((r) => r.data.draft),

  update: (id: number, patch: { subject?: string; recipient?: string; body?: string }) =>
    api.patch<{ data: { draft: EmailDraft } }>(`/emails/${id}`, patch).then((r) => r.data.draft),

  remove: (id: number) => api.delete<{ data: { status: string } }>(`/emails/${id}`),

  /** Records approval only. The app never sends the email. */
  confirm: (id: number) => api.post<{ data: { draft: EmailDraft } }>(`/emails/${id}/confirm`, { confirm: true }).then((r) => r.data.draft),

  subjectOptions: (id: number) => api.post<{ data: { options: string[] } }>(`/emails/${id}/subject-options`).then((r) => r.data.options),

  aiAction: (id: number, action: string) =>
    api
      .post<{ data: { status: "completed" | "unavailable"; reason?: string; code?: string; data?: { action: string; suggestion: string; note: string } } }>(`/emails/${id}/ai/${action}`)
      .then((r) => r.data),
};
