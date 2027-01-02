import type { ReactNode } from "react";

import { Button } from "./Button";
import { Icon, type IconName } from "./Icon";

/** Shown when a list or page has no records yet. Never contains invented data. */
export function EmptyState({
  icon = "tasks",
  title,
  description,
  action,
}: {
  icon?: IconName;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 px-6 py-12 text-center dark:border-slate-700">
      <span className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-300">
        <Icon name={icon} className="h-6 w-6" />
      </span>
      <h2 className="mt-4 text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h2>
      {description && <p className="mt-1 max-w-sm text-sm text-slate-500 dark:text-slate-400">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

/** Shown when a request failed. Offers recovery where possible. */
export function ErrorState({
  title = "Something went wrong",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div role="alert" className="flex flex-col items-center justify-center rounded-xl border border-rose-200 bg-rose-50/60 px-6 py-10 text-center dark:border-rose-500/30 dark:bg-rose-500/5">
      <Icon name="alert" className="h-8 w-8 text-rose-600 dark:text-rose-400" />
      <h3 className="mt-3 text-sm font-semibold text-rose-900 dark:text-rose-100">{title}</h3>
      <p className="mt-1 max-w-sm text-sm text-rose-800/80 dark:text-rose-200/80">{message}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry} className="mt-4">
          Try again
        </Button>
      )}
    </div>
  );
}
