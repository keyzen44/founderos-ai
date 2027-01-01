import { cn } from "../../lib/cn";

interface SpinnerProps {
  size?: "sm" | "md" | "lg";
  label?: string;
  className?: string;
}

const SIZE = { sm: "h-4 w-4 border-2", md: "h-6 w-6 border-2", lg: "h-10 w-10 border-[3px]" };

/** Accessible spinner. The label is announced to screen readers only. */
export function Spinner({ size = "md", label = "Loading", className }: SpinnerProps) {
  return (
    <span
      role="status"
      className={cn(
        "inline-block animate-spin rounded-full border-indigo-500 border-t-transparent",
        SIZE[size],
        className,
      )}
    >
      <span className="sr-only">{label}</span>
    </span>
  );
}

/** Full-width loading state used in content areas. */
export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-12 text-sm text-slate-500 dark:text-slate-400">
      <Spinner size="lg" label={label} />
      <p>{label}</p>
    </div>
  );
}
