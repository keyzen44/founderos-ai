import { api } from "./client";

export interface SearchHit {
  category: string;
  category_label: string;
  id: number;
  title: string;
  snippet: string;
  path: string;
  stakeholder_id?: number;
}

export interface SearchGroup {
  category: string;
  label: string;
  results: SearchHit[];
}

export interface SearchResponse {
  query: string;
  total: number;
  groups: SearchGroup[];
  skipped: string[];
}

export interface SearchSuggestion {
  category: string;
  category_label: string;
  title: string;
  path: string;
  id: number;
}

export const searchApi = {
  search: (q: string, categories?: string[]) => {
    const qs = new URLSearchParams({ q });
    if (categories?.length) qs.set("categories", categories.join(","));
    return api.get<{ data: SearchResponse }>(`/search?${qs.toString()}`).then((r) => r.data);
  },
  suggest: (q: string) => api.get<{ data: { suggestions: SearchSuggestion[] } }>(`/search/suggest?${new URLSearchParams({ q }).toString()}`).then((r) => r.data.suggestions),
};

/** Category keys the backend searches, with labels for the filter chips. */
export const SEARCH_CATEGORIES: { key: string; label: string }[] = [
  { key: "tasks", label: "Tasks" },
  { key: "meetings", label: "Meetings" },
  { key: "stakeholders", label: "Stakeholders" },
  { key: "requests", label: "Requests" },
  { key: "notes", label: "Notes" },
  { key: "documents", label: "Documents" },
  { key: "research", label: "Research" },
];
