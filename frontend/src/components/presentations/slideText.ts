import type { ChartData, Slide, SlideInput, TableData } from "../../api/presentations";

/** Text form of a slide. Tables and chart rows use one line each, with "|" between cells. */
export interface SlideDraft {
  kind: string;
  title: string;
  body: string;
  bullets: string;
  tableHeaders: string;
  tableRows: string;
  chartTitle: string;
  chartRows: string;
}

export function draftFromSlide(slide: Slide): SlideDraft {
  return {
    kind: slide.kind,
    title: slide.title,
    body: slide.body,
    bullets: slide.bullets.join("\n"),
    tableHeaders: (slide.table.headers ?? []).join(" | "),
    tableRows: (slide.table.rows ?? []).map((r) => r.join(" | ")).join("\n"),
    chartTitle: slide.chart.title ?? "",
    chartRows: (slide.chart.labels ?? []).map((l, i) => `${l} | ${(slide.chart.values ?? [])[i] ?? ""}`).join("\n"),
  };
}

const splitCells = (line: string) => line.split("|").map((c) => c.trim());

export function slideInputFromDraft(draft: SlideDraft): SlideInput {
  const bullets = draft.bullets.split("\n").map((l) => l.trim()).filter(Boolean);
  const headers = draft.tableHeaders.trim() ? splitCells(draft.tableHeaders) : [];
  const rows = draft.tableRows.split("\n").map((l) => l.trim()).filter(Boolean).map(splitCells);
  const table: Partial<TableData> = headers.length || rows.length ? { headers, rows } : {};

  const chartLines = draft.chartRows.split("\n").map((l) => l.trim()).filter(Boolean).map(splitCells);
  const chart: Partial<ChartData> = {
    title: draft.chartTitle.trim(),
    labels: chartLines.map((c) => c[0] ?? ""),
    values: chartLines.map((c) => (c[1] ? Number(c[1]) : Number.NaN)),
  };

  return {
    kind: draft.kind as SlideInput["kind"],
    title: draft.title.trim(),
    body: draft.body.trim(),
    bullets,
    table,
    chart,
  };
}
