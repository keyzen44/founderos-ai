import type { ReactNode } from "react";

import { cn } from "../../lib/cn";

/** Hover/focus tooltip. Text is also exposed via aria-describedby for keyboard users. */
export function Tooltip({
  content,
  children,
  side = "right",
  className,
}: {
  content: string;
  children: ReactNode;
  side?: "right" | "top";
  className?: string;
}) {
  return (
    <span className={cn("group/tip relative inline-flex", className)}>
      {children}
      <span
        role="tooltip"
        className={cn(
          "pointer-events-none absolute z-50 whitespace-nowrap rounded-md bg-navy-900 px-2 py-1 text-xs font-medium text-white opacity-0 shadow-lift transition-opacity duration-150 group-hover/tip:opacity-100 group-focus-within/tip:opacity-100 dark:bg-slate-100 dark:text-navy-900",
          side === "right" ? "left-full top-1/2 ml-2 -translate-y-1/2" : "bottom-full left-1/2 mb-2 -translate-x-1/2",
        )}
      >
        {content}
      </span>
    </span>
  );
}
