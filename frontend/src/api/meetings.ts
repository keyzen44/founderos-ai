import { api } from "./client";
import type { Task } from "./tasks";

export type MeetingStatus = "scheduled" | "held" | "cancelled";
export type ActionStatus = "proposed" | "approved" | "rejected";
export type ExportFormat = "docx" | "pdf" | "xlsx";

export const MEETING_STATUS_LABELS: Record<MeetingStatus, string> = {
  scheduled: "Scheduled",
  held: "Held",
  cancelled: "Cancelled",
};

export interface ActionItem {
  id: number;
  meeting_id?: number;
  title: string;
  owner: { id: number; full_name: string } | null;
  due_at: string | null;
  due_local: string | null;
  priority: "critical" | "high" | "medium" | "low";
  status: ActionStatus;
  task_id: number | null;
}

export interface Meeting {
  id: number;
  title: string;
  status: MeetingStatus;
  starts_at: string | null;
  starts_local: string | null;
  timezone: string;
  location: string;
  agenda: string;
  calendar_event_id: number | null;
  action_items: ActionItem[];
  updated_at: string | null;
  // Present for founder and assistant only.
  attendees?: string[];
  stakeholders?: { id: number; name: string }[];
  notes?: string;
  summary?: string;
  transcript_filename?: string;
  has_transcript?: boolean;
}

export type MeetingInput = {
  title: string;
  status?: MeetingStatus;
  starts_at?: string | null;
  location?: string;
  attendees?: string[];
  agenda?: string;
  notes?: string;
  stakeholder_ids?: number[];
};

export interface MeetingFilters {
  q?: string;
  status?: string;
  from?: string;
  to?: string;
}

export const meetingsApi = {
  list: (filters: MeetingFilters) => {
    const qs = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => v && qs.set(k, v));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: { items: Meeting[]; timezone: string } }>(`/meetings${suffix}`).then((r) => r.data);
  },

  get: (id: number) => api.get<{ data: { meeting: Meeting } }>(`/meetings/${id}`).then((r) => r.data.meeting),

  create: (input: MeetingInput) => api.post<{ data: { meeting: Meeting } }>("/meetings", input).then((r) => r.data.meeting),

  update: (id: number, patch: Partial<MeetingInput> & { summary?: string }) =>
    api.patch<{ data: { meeting: Meeting } }>(`/meetings/${id}`, patch).then((r) => r.data.meeting),

  remove: (id: number) => api.delete<{ data: { status: string } }>(`/meetings/${id}`),

  uploadTranscript: (id: number, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return api.post<{ data: { meeting: Meeting } }>(`/meetings/${id}/transcript`, body).then((r) => r.data.meeting);
  },

  agendaDraft: (id: number) =>
    api.post<{ data: { draft: string } }>(`/meetings/${id}/agenda/draft`).then((r) => r.data.draft),

  /** Drafts a summary from the meeting text. Nothing is saved; the user reviews the draft first. */
  extractSummary: (id: number) =>
    api
      .post<{ data: SummaryExtraction }>(`/meetings/${id}/summary/extract`)
      .then((r) => r.data),

  addActionItem: (id: number, input: { title: string; owner_id?: number | null; due_at?: string | null; priority?: string }) =>
    api.post<{ data: { action_item: ActionItem } }>(`/meetings/${id}/action-items`, input).then((r) => r.data.action_item),

  editActionItem: (itemId: number, patch: Partial<{ title: string; owner_id: number | null; due_at: string | null; priority: string }>) =>
    api.patch<{ data: { action_item: ActionItem } }>(`/meetings/action-items/${itemId}`, patch).then((r) => r.data.action_item),

  deleteActionItem: (itemId: number) => api.delete<{ data: { status: string } }>(`/meetings/action-items/${itemId}`),

  approveActionItem: (itemId: number) =>
    api
      .post<{ data: { action_item: ActionItem; task: Task } }>(`/meetings/action-items/${itemId}/approve`)
      .then((r) => r.data),

  rejectActionItem: (itemId: number) =>
    api.post<{ data: { action_item: ActionItem } }>(`/meetings/action-items/${itemId}/reject`).then((r) => r.data.action_item),

  /** Same-origin URL so the browser sends the session cookie and downloads the file. */
  exportUrl: (id: number, format: ExportFormat) => `/api/v1/meetings/${id}/export?format=${format}`,
};

export type SummaryExtraction =
  | { status: "completed"; data: { summary: string; decisions: string[]; action_items: { title: string; owner: string; due: string }[] } }
  | { status: "unavailable"; reason: string; code?: string };
