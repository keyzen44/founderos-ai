import { api } from "./client";

export type ResearchCategory = "market" | "competitor" | "customer" | "regulatory" | "technology" | "funding" | "general";
export type ResearchDepth = "quick" | "standard" | "deep";
export type ResearchFormat = "brief" | "report" | "table";
export type SourceVerification = "unverified" | "link_opened" | "checked" | "not_found";

export interface ResearchCatalogue {
  categories: { key: ResearchCategory; label: string }[];
  depths: ResearchDepth[];
  formats: ResearchFormat[];
  verification: { key: SourceVerification; label: string }[];
}

export interface ResearchSource {
  id: number;
  title: string;
  url: string;
  publisher: string;
  published_on: string;
  verification: SourceVerification;
  verification_label: string;
  notes: string;
}

export interface ResearchRunInfo {
  id: number;
  query: string;
  status: "unavailable" | "completed" | "failed";
  reason: string;
  created_at: string | null;
}

export interface ResearchReport {
  id: number;
  title: string;
  category: ResearchCategory;
  category_label: string;
  query: string;
  depth: ResearchDepth;
  source_count: number;
  report_format: ResearchFormat;
  body: string;
  author: { id: number; full_name: string } | null;
  updated_at: string | null;
  sources: ResearchSource[];
  verified_count: number;
  runs: ResearchRunInfo[];
  live_research: "configured" | "unavailable";
}

export interface ReportSummary {
  id: number;
  title: string;
  category_label: string;
  updated_at: string;
  source_count: number;
}

export type ResearchInput = {
  title?: string;
  query: string;
  category: ResearchCategory;
  depth: ResearchDepth;
  source_count: number;
  report_format: ResearchFormat;
};

export type SourceInput = {
  title: string;
  url: string;
  publisher?: string;
  published_on?: string;
  notes?: string;
};

export const researchApi = {
  catalogue: () => api.get<{ data: ResearchCatalogue }>("/research/catalogue").then((r) => r.data),

  list: (filters: { q?: string; category?: string }) => {
    const qs = new URLSearchParams();
    if (filters.q) qs.set("q", filters.q);
    if (filters.category) qs.set("category", filters.category);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: { items: ReportSummary[] } }>(`/research${suffix}`).then((r) => r.data.items);
  },

  get: (id: number) => api.get<{ data: { report: ResearchReport } }>(`/research/${id}`).then((r) => r.data.report),

  create: (input: ResearchInput) => api.post<{ data: { report: ResearchReport } }>("/research", input).then((r) => r.data.report),

  update: (id: number, patch: { title?: string; body?: string; category?: ResearchCategory }) =>
    api.patch<{ data: { report: ResearchReport } }>(`/research/${id}`, patch).then((r) => r.data.report),

  remove: (id: number) => api.delete<{ data: { status: string } }>(`/research/${id}`),

  addSource: (id: number, input: SourceInput) =>
    api.post<{ data: { report: ResearchReport } }>(`/research/${id}/sources`, input).then((r) => r.data.report),

  updateSource: (id: number, sourceId: number, patch: { verification?: SourceVerification; notes?: string }) =>
    api.patch<{ data: { report: ResearchReport } }>(`/research/${id}/sources/${sourceId}`, patch).then((r) => r.data.report),

  removeSource: (id: number, sourceId: number) =>
    api.delete<{ data: { report: ResearchReport } }>(`/research/${id}/sources/${sourceId}`).then((r) => r.data.report),

  run: (id: number) =>
    api.post<{ data: { run: { id: number; status: string; reason: string }; report: ResearchReport } }>(`/research/${id}/run`).then((r) => r.data),

  exportUrl: (id: number, format: "docx" | "pdf") => `/api/v1/research/${id}/export?format=${format}`,
};
