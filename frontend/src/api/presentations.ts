import { api } from "./client";

export type SlideKind = "title" | "agenda" | "content" | "findings" | "recommendations" | "conclusion" | "table" | "chart";
export type DeckTheme = "ink" | "harbour" | "mono";

export interface TableData {
  headers: string[];
  rows: string[][];
}

export interface ChartData {
  title: string;
  labels: string[];
  values: number[];
}

export interface Slide {
  id: number;
  position: number;
  kind: SlideKind;
  kind_label: string;
  title: string;
  body: string;
  bullets: string[];
  table: Partial<TableData>;
  chart: Partial<ChartData>;
  warnings: string[];
}

export interface Deck {
  id: number;
  title: string;
  subtitle: string;
  theme: DeckTheme;
  theme_label: string;
  author: { id: number; full_name: string } | null;
  updated_at: string | null;
  slide_count: number;
  slides: Slide[];
}

export interface DeckSummary {
  id: number;
  title: string;
  theme_label: string;
  slide_count: number;
  updated_at: string | null;
}

export interface Catalogue {
  kinds: { key: SlideKind; label: string }[];
  themes: { key: DeckTheme; label: string }[];
}

export type SlideInput = {
  kind?: SlideKind;
  title?: string;
  body?: string;
  bullets?: string[];
  table?: Partial<TableData>;
  chart?: Partial<ChartData>;
};

export const presentationsApi = {
  catalogue: () => api.get<{ data: Catalogue }>("/presentations/catalogue").then((r) => r.data),
  list: () => api.get<{ data: { items: DeckSummary[] } }>("/presentations").then((r) => r.data.items),
  get: (id: number) => api.get<{ data: { presentation: Deck } }>(`/presentations/${id}`).then((r) => r.data.presentation),
  create: (input: { title: string; subtitle: string; theme: DeckTheme }) =>
    api.post<{ data: { presentation: Deck } }>("/presentations", input).then((r) => r.data.presentation),
  update: (id: number, input: Partial<{ title: string; subtitle: string; theme: DeckTheme }>) =>
    api.patch<{ data: { presentation: Deck } }>(`/presentations/${id}`, input).then((r) => r.data.presentation),
  remove: (id: number) => api.delete<{ data: { status: string } }>(`/presentations/${id}`),
  addSlide: (id: number, input: SlideInput) =>
    api.post<{ data: { presentation: Deck } }>(`/presentations/${id}/slides`, input).then((r) => r.data.presentation),
  updateSlide: (id: number, slideId: number, input: SlideInput) =>
    api.patch<{ data: { presentation: Deck } }>(`/presentations/${id}/slides/${slideId}`, input).then((r) => r.data.presentation),
  removeSlide: (id: number, slideId: number) =>
    api.delete<{ data: { presentation: Deck } }>(`/presentations/${id}/slides/${slideId}`).then((r) => r.data.presentation),
  moveSlide: (id: number, slideId: number, direction: "up" | "down") =>
    api.post<{ data: { presentation: Deck } }>(`/presentations/${id}/slides/${slideId}/move`, { direction }).then((r) => r.data.presentation),
  /** Same-origin URL so the browser sends the session cookie and downloads the file. */
  exportUrl: (id: number) => `/api/v1/presentations/${id}/export`,
};
