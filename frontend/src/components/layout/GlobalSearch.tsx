import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { filterNavItems } from "../../lib/navigation";
import { Alert } from "../ui/Alert";
import { Icon } from "../ui/Icon";
import { Modal } from "../ui/Modal";

/**
 * Global search. Stage 1 searches module names only (real, client-side navigation).
 * Searching records (tasks, meetings, stakeholders…) is delivered in Stage 7 with
 * permission-aware backend results.
 */
export function GlobalSearch() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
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

  const results = useMemo(() => filterNavItems(query), [query]);

  const close = () => {
    setOpen(false);
    setQuery("");
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open search"
        className="flex h-9 w-full max-w-xs items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 text-sm text-slate-500 transition-colors hover:border-slate-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:bg-navy-950 dark:text-slate-400 dark:hover:border-slate-700"
      >
        <Icon name="search" className="h-4 w-4" />
        <span className="flex-1 truncate text-left">Search modules…</span>
        <kbd className="hidden rounded border border-slate-300 px-1.5 text-[10px] font-medium text-slate-500 md:inline dark:border-slate-700">Ctrl K</kbd>
      </button>

      <Modal open={open} onClose={close} title="Search" description="Find a module. Record search arrives in Stage 7." size="md">
        <label htmlFor="global-search-input" className="sr-only">
          Search modules
        </label>
        <div className="relative">
          <Icon name="search" className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            id="global-search-input"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && results[0]) {
                navigate(results[0].path);
                close();
              }
            }}
            placeholder="Type a module name…"
            className="h-11 w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/40 dark:border-slate-700 dark:bg-navy-950 dark:text-slate-100"
          />
        </div>

        <div className="mt-4">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Modules</p>
          {results.length === 0 ? (
            <p className="py-6 text-center text-sm text-slate-500">No modules match “{query}”.</p>
          ) : (
            <ul className="flex flex-col gap-1">
              {results.map((item) => (
                <li key={item.key}>
                  <button
                    type="button"
                    onClick={() => {
                      navigate(item.path);
                      close();
                    }}
                    className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100 focus-visible:bg-slate-100 focus-visible:outline-none dark:hover:bg-slate-800 dark:focus-visible:bg-slate-800"
                  >
                    <Icon name={item.icon} className="h-4 w-4 text-slate-500" />
                    <span className="flex-1 font-medium text-slate-800 dark:text-slate-100">{item.label}</span>
                    {!item.implemented && <span className="text-xs text-slate-500">Planned</span>}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="mt-4">
          <Alert tone="info">Record search across tasks, meetings, stakeholders and documents is delivered in Stage 7 with permission checks.</Alert>
        </div>
      </Modal>
    </>
  );
}
