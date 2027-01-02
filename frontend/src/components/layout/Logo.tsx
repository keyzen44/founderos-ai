import { Link } from "react-router-dom";

import { cn } from "../../lib/cn";

export function Logo({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <Link to="/" className={cn("inline-flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500", className)} aria-label={compact ? "FounderOS AI home" : undefined}>
      <span aria-hidden="true" className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-navy-700 to-indigo-600 text-sm font-bold text-white shadow-sm">
        F
      </span>
      {!compact && <span className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">FounderOS AI</span>}
    </Link>
  );
}
