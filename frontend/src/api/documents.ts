import { api } from "./client";

export type DocumentType =
  | "memo" | "letter" | "proposal" | "board_update" | "meeting_minutes"
  | "policy" | "statement_of_work" | "report" | "one_pager";
export type DocumentVisibility = "private" | "team";
export type DocumentFormat = "docx" | "pdf";

export interface DocumentVersion {
  version_no: number;
  title: string;
  note: string;
  created_at: string | null;
}

export interface DocumentSummary {
  id: number;
  title: string;
  doc_type: DocumentType;
  visibility: DocumentVisibility;
  author: { id: number; full_name: string } | null;
  has_original: boolean;
  original_filename: string;
  original_sha256: string;
  updated_at: string | null;
  released_at: string | null;
}

export interface DocumentDetail extends DocumentSummary {
  content: string;
  versions: DocumentVersion[];
}

export type DocumentInput = {
  title: string;
  doc_type: DocumentType;
  visibility: DocumentVisibility;
  content?: string;
  use_template?: boolean;
};

export const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  memo: "Memo",
  letter: "Letter",
  proposal: "Proposal",
  board_update: "Board update",
  meeting_minutes: "Meeting minutes",
  policy: "Policy",
  statement_of_work: "Statement of work",
  report: "Report",
  one_pager: "One-pager",
};

export const documentsApi = {
  list: (filters: { q?: string; doc_type?: string }) => {
    const qs = new URLSearchParams();
    if (filters.q) qs.set("q", filters.q);
    if (filters.doc_type) qs.set("doc_type", filters.doc_type);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: { items: DocumentSummary[] } }>(`/documents${suffix}`).then((r) => r.data.items);
  },

  get: (id: number) => api.get<{ data: { document: DocumentDetail } }>(`/documents/${id}`).then((r) => r.data.document),

  create: (input: DocumentInput) =>
    api.post<{ data: { document: DocumentDetail } }>("/documents", input).then((r) => r.data.document),

  update: (id: number, patch: { title?: string; content?: string; visibility?: DocumentVisibility; note?: string }) =>
    api.patch<{ data: { document: DocumentDetail } }>(`/documents/${id}`, patch).then((r) => r.data.document),

  remove: (id: number) => api.delete<{ data: { status: string } }>(`/documents/${id}`),

  /** Suggestion only. Nothing is saved; the user applies it in the editor and saves. */
  assist: (id: number, action: DocumentAssistAction, instruction: string) =>
    api
      .post<{ data: DocumentAssistResult }>(`/documents/${id}/ai/${action}`, { instruction })
      .then((r) => r.data),

  restore: (id: number, versionNo: number) =>
    api.post<{ data: { document: DocumentDetail } }>(`/documents/${id}/restore/${versionNo}`).then((r) => r.data.document),

  upload: (file: File, visibility: DocumentVisibility) => {
    const body = new FormData();
    body.append("file", file);
    return api
      .post<{ data: { document: DocumentDetail } }>(`/documents/upload?visibility=${visibility}`, body)
      .then((r) => r.data.document);
  },

  /** Same-origin URLs so the browser sends the session cookie and downloads the file. */
  exportUrl: (id: number, format: DocumentFormat) => `/api/v1/documents/${id}/export?format=${format}`,
  originalUrl: (id: number) => `/api/v1/documents/${id}/original`,
};

export type DocumentAssistAction = "draft" | "rewrite" | "grammar" | "summarize";

export type DocumentAssistResult =
  | { status: "completed"; data: { action: string; suggestion: string; note: string } }
  | { status: "unavailable"; reason: string; code?: string };

