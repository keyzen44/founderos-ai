import { api } from "./client";

export interface ReportTypeInfo {
  key: string;
  label: string;
}

export interface ReportCard {
  label: string;
  value: number | string;
}

export interface ReportTable {
  title: string;
  headers: string[];
  rows: (string | number | null)[][];
  truncated: boolean;
}

export interface ReportChartItem {
  label: string;
  count: number;
}

export interface Report {
  type: string;
  title: string;
  period: { from: string; to: string; timezone: string };
  generated_at: string;
  available: boolean;
  unavailable_reason: string;
  cards: ReportCard[];
  tables: ReportTable[];
  chart: { title: string; items: ReportChartItem[] } | null;
}

export type ReportFormat = "xlsx" | "docx" | "pdf";

export interface ReportRange {
  date_from?: string;
  date_to?: string;
}

function rangeQuery(range: ReportRange): string {
  const qs = new URLSearchParams();
  if (range.date_from) qs.set("date_from", range.date_from);
  if (range.date_to) qs.set("date_to", range.date_to);
  return qs.toString() ? `?${qs.toString()}` : "";
}

export const reportsApi = {
  types: () => api.get<{ data: { types: ReportTypeInfo[] } }>("/reports/types").then((r) => r.data.types),
  run: (type: string, range: ReportRange) =>
    api.get<{ data: { report: Report } }>(`/reports/${type}${rangeQuery(range)}`).then((r) => r.data.report),
  /** Same-origin URL so the browser sends the session cookie and downloads the file. */
  exportUrl: (type: string, format: ReportFormat, range: ReportRange) => {
    const qs = new URLSearchParams({ format });
    if (range.date_from) qs.set("date_from", range.date_from);
    if (range.date_to) qs.set("date_to", range.date_to);
    return `/api/v1/reports/${type}/export?${qs.toString()}`;
  },
};
