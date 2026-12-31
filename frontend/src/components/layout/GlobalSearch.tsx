import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

import { SEARCH_CATEGORIES, searchApi, type SearchGroup, type SearchResponse, type SearchSuggestion } from "../../api/search";
import { useAuth } from "../../lib/AuthContext";
import { cn } from "../../lib/cn";
import { filterNavItems } from "../../lib/navigation";
import { describeError } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Icon } from "../ui/Icon";
import { Modal } from "../ui/Modal";

const MIN_QUERY = 2;

/**
 * Global search: module names (client side) plus permission-aware record results
 * from the backend, grouped by category, with suggestions and category filters.
 */
export function GlobalSearch() {
  const { hasPermission } = useAuth();
  const canSearchRecords = hasPermission("search:read");
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [categories, setCategories] = useState<string[]>([]);
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [suggestions, setSuggestions] = useState<SearchSuggestion[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen(true);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const trimmed = query.trim();
  const ready = canSearchRecords && trimmed.length >= MIN_QUERY;

  // Debounced search. A stale response is ignored when the query changes first.
  useEffect(() => {
    if (!ready) {
      setResults(null);
      setSuggestions([]);
      setSearching(false);
      setError(null);
      return;
    }
    let active = true;
    setSearching(true);
    const timer = window.setTimeout(() => {
      Promise.all([searchApi.search(trimmed, categories), searchApi.suggest(trimmed)])
        .then(([found, quick]) => {
          if (!active) return;
          setResults(found);
          setSuggestions(quick);
          setError(null);
        })
        .catch((err) => active && setError(describeError(err)))
        .finally(() => active && setSearching(false));
    }, 250);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [ready, trimmed, categories]);

  const moduleResults = useMemo(() => filterNavItems(query), [query]);

  const close = () => {
    setOpen(false);
    setQuery("");
    setCategories([]);
    setResults(null);
    setSuggestions([]);
    setError(null);
  };

  const go = (path: string) => {
    navigate(path);
    close();
  };

  const toggleCategory = (key: string) =>
    setCategories((cur) => (cur.includes(key) ? cur.filter((c) => c !== key) : [...cur, key]));

  const firstTarget = suggestions[0]?.path ?? moduleResults[0]?.path;
  const hasRecordResults = (results?.groups.length ?? 0) > 0;

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open search"
        className="flex h-9 w-full max-w-xs items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 text-sm text-slate-500 transition-colors hover:border-slate-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:bg-navy-950 dark:text-slate-400 dark:hover:border-slate-700"
      >
        <Icon name="search" className="h-4 w-4" />
        <span className="flex-1 truncate text-left">Search tasks, people, documents…</span>
        <kbd className="hidden rounded border border-slate-300 px-1.5 text-[10px] font-medium text-slate-500 md:inline dark:border-slate-700">Ctrl K</kbd>
      </button>

      <Modal open={open} onClose={close} title="Search" description="Find modules and records you are allowed to see." size="lg">
        <label htmlFor="global-search-input" className="sr-only">
          Search modules and records
        </label>
        <div className="relative">
          <Icon name="search" className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            id="global-search-input"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && firstTarget) go(firstTarget);
            }}
            placeholder="Type a name, task, meeting or document…"
            autoComplete="off"
            className="h-11 w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/40 dark:border-slate-700 dark:bg-navy-950 dark:text-slate-100"
          />
        </div>

        {canSearchRecords && (
          <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Filter by category">
            {SEARCH_CATEGORIES.map((c) => {
              const on = categories.includes(c.key);
              return (
                <button
                  key={c.key}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggleCategory(c.key)}
                  className={cn(
                    "rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
                    on
                      ? "border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-200"
                      : "border-slate-300 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800",
                  )}
                >
                  {c.label}
                </button>
              );
            })}
          </div>
        )}

        <div className="mt-4 max-h-[60vh] overflow-y-auto pr-1">
          {canSearchRecords && trimmed.length > 0 && trimmed.length < MIN_QUERY && (
            <p className="py-2 text-sm text-slate-500">Type at least two characters to search records.</p>
          )}

          {error && (
            <div className="mb-3">
              <Alert tone="danger">{error}</Alert>
            </div>
          )}

          {ready && suggestions.length > 0 && (
            <Section title="Suggestions">
              {suggestions.map((s) => (
                <ResultButton key={`s-${s.category}-${s.id}`} onClick={() => go(s.path)} source={s.category_label} title={s.title} />
              ))}
            </Section>
          )}

          {ready && results && hasRecordResults && results.groups.map((group: SearchGroup) => (
            <Section key={group.category} title={group.label}>
              {group.results.map((hit) => (
                <ResultButton
                  key={`${group.category}-${hit.id}`}
                  onClick={() => go(hit.path)}
                  source={hit.category_label}
                  title={hit.title}
                  snippet={hit.snippet}
                />
              ))}
            </Section>
          ))}

          {ready && results && !searching && !hasRecordResults && !error && (
            <p className="py-4 text-center text-sm text-slate-500">No records match “{trimmed}”.</p>
          )}
          {ready && searching && !results && <p className="py-4 text-center text-sm text-slate-500">Searching…</p>}

          {ready && results && results.skipped.length > 0 && (
            <p className="mt-3 text-xs text-slate-500">
              Not searched for your role: {results.skipped.join(", ")}.
            </p>
          )}

          {moduleResults.length > 0 && (
            <Section title="Modules">
              {moduleResults.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => go(item.path)}
                  className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100 focus-visible:bg-slate-100 focus-visible:outline-none dark:hover:bg-slate-800 dark:focus-visible:bg-slate-800"
                >
                  <Icon name={item.icon} className="h-4 w-4 text-slate-500" />
                  <span className="flex-1 font-medium text-slate-800 dark:text-slate-100">{item.label}</span>
                  {!item.implemented && <span className="text-xs text-slate-500">Planned</span>}
                </button>
              ))}
            </Section>
          )}

          {!ready && moduleResults.length === 0 && trimmed.length > 0 && (
            <p className="py-6 text-center text-sm text-slate-500">No modules match “{query}”.</p>
          )}
        </div>
      </Modal>
    </>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mb-4">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</p>
      <ul className="flex flex-col gap-1">
        {Array.isArray(children) ? children.map((c, i) => <li key={i}>{c}</li>) : <li>{children}</li>}
      </ul>
    </div>
  );
}

function ResultButton({ onClick, source, title, snippet }: { onClick: () => void; source: string; title: string; snippet?: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex w-full flex-col rounded-lg px-3 py-2 text-left hover:bg-slate-100 focus-visible:bg-slate-100 focus-visible:outline-none dark:hover:bg-slate-800 dark:focus-visible:bg-slate-800"
    >
      <span className="text-xs text-slate-500">{source}</span>
      <span className="text-sm font-medium text-slate-800 dark:text-slate-100">{title}</span>
      {snippet && <span className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{snippet}</span>}
    </button>
  );
}
