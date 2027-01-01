import { api } from "./client";

export type ColumnType = "text" | "number" | "date" | "select" | "checkbox";
export type CellValue = string | number | boolean | null;

export interface TrackerColumn {
  key: string;
  label: string;
  type: ColumnType;
  options: string[];
  required: boolean;
}

export interface TrackerSummaryInfo {
  id: number;
  name: string;
  template_key: string;
  source_filename: string;
  created_by: { id: number; full_name: string } | null;
  updated_at: string | null;
  columns: TrackerColumn[];
  row_count: number;
}

export interface TrackerRowData {
  id: number;
  position: number;
  values: Record<string, CellValue>;
  overdue: boolean;
}

export interface TrackerSummary {
  row_count: number;
  overdue_count: number;
  status_counts: Record<string, number>;
  totals: Record<string, number>;
  chart: { label: string; count: number }[];
}

export interface TrackerDetail {
  tracker: TrackerSummaryInfo;
  rows: TrackerRowData[];
  summary: TrackerSummary;
  today: string;
}

export interface TemplateInfo {
  key: string;
  label: string;
  columns: TrackerColumn[];
}

export interface TrackerQuery {
  q?: string;
  filter_key?: string;
  filter_value?: string;
  overdue?: boolean;
  sort?: string;
  desc?: boolean;
  chart_by?: string;
}

export interface UploadPreview {
  columns: { key: string; label: string; type: ColumnType }[];
  sample: string[][];
  row_count: number;
}

export const trackersApi = {
  templates: () => api.get<{ data: { templates: TemplateInfo[] } }>("/trackers/catalogue").then((r) => r.data.templates),

  list: () => api.get<{ data: { items: TrackerSummaryInfo[] } }>("/trackers").then((r) => r.data.items),

  create: (name: string, templateKey: string) =>
    api.post<{ data: { tracker: TrackerSummaryInfo } }>("/trackers", { name, template_key: templateKey }).then((r) => r.data.tracker),

  preview: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return api.post<{ data: UploadPreview }>("/trackers/preview", body).then((r) => r.data);
  },

  importFile: (file: File, name: string) => {
    const body = new FormData();
    body.append("file", file);
    return api
      .post<{ data: { tracker: TrackerSummaryInfo } }>(`/trackers/import?name=${encodeURIComponent(name)}`, body)
      .then((r) => r.data.tracker);
  },

  get: (id: number, query: TrackerQuery) => {
    const qs = new URLSearchParams();
    if (query.q) qs.set("q", query.q);
    if (query.filter_key) qs.set("filter_key", query.filter_key);
    if (query.filter_value) qs.set("filter_value", query.filter_value);
    if (query.overdue) qs.set("overdue", "true");
    if (query.sort) qs.set("sort", query.sort);
    if (query.desc) qs.set("desc", "true");
    if (query.chart_by) qs.set("chart_by", query.chart_by);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: TrackerDetail }>(`/trackers/${id}${suffix}`).then((r) => r.data);
  },

  rename: (id: number, name: string) =>
    api.patch<{ data: { tracker: TrackerSummaryInfo } }>(`/trackers/${id}`, { name }).then((r) => r.data.tracker),

  remove: (id: number) => api.delete<{ data: { status: string } }>(`/trackers/${id}`),

  addRow: (id: number, values: Record<string, CellValue>) =>
    api.post<{ data: { row: TrackerRowData } }>(`/trackers/${id}/rows`, { values }).then((r) => r.data.row),

  updateRow: (id: number, rowId: number, values: Record<string, CellValue>) =>
    api.patch<{ data: { row: TrackerRowData } }>(`/trackers/${id}/rows/${rowId}`, { values }).then((r) => r.data.row),

  deleteRow: (id: number, rowId: number) => api.delete<{ data: { status: string } }>(`/trackers/${id}/rows/${rowId}`),

  /** Same-origin URL so the browser sends the session cookie and downloads the file. */
  exportUrl: (id: number) => `/api/v1/trackers/${id}/export`,
};
