import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";

import { cn } from "../../lib/cn";
import { Icon } from "./Icon";

type ToastTone = "success" | "info" | "danger";

interface ToastItem {
  id: number;
  tone: ToastTone;
  title: string;
  message?: string;
}

interface ToastContextValue {
  notify: (toast: { tone?: ToastTone; title: string; message?: string }) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);
const TOAST_LIFETIME_MS = 4500;
const MAX_VISIBLE = 3;

const TONE_ICON = { success: "check", info: "info", danger: "alert" } as const;
const TONE_CLASS = {
  success: "text-emerald-600 dark:text-emerald-400",
  info: "text-indigo-600 dark:text-indigo-400",
  danger: "text-rose-600 dark:text-rose-400",
} as const;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const nextId = useRef(0);

  const dismiss = useCallback((id: number) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const notify = useCallback<ToastContextValue["notify"]>(
    ({ tone = "success", title, message }) => {
      nextId.current += 1;
      const id = nextId.current;
      setItems((prev) => [...prev.slice(-(MAX_VISIBLE - 1)), { id, tone, title, message }]);
      window.setTimeout(() => dismiss(id), TOAST_LIFETIME_MS);
    },
    [dismiss],
  );

  const value = useMemo(() => ({ notify }), [notify]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-0 z-[60] flex flex-col items-center gap-2 p-4 sm:items-end"
      >
        {items.map((item) => (
          <div
            key={item.id}
            role="status"
            className="animate-fade-in pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-lift dark:border-slate-800 dark:bg-navy-900"
          >
            <Icon name={TONE_ICON[item.tone]} className={cn("mt-0.5 h-5 w-5", TONE_CLASS[item.tone])} />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-slate-900 dark:text-slate-100">{item.title}</p>
              {item.message && <p className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">{item.message}</p>}
            </div>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label="Dismiss notification"
              className="rounded-md p-1 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
            >
              <Icon name="close" className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used inside ToastProvider");
  }
  return ctx;
}
