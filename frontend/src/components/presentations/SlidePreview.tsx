import type { DeckTheme, Slide } from "../../api/presentations";
import { cn } from "../../lib/cn";

const ACCENT: Record<DeckTheme, string> = { ink: "bg-indigo-600", harbour: "bg-teal-700", mono: "bg-slate-600" };

/** Approximate on-screen view of a slide. The exported PPTX holds the same content. */
export function SlidePreview({ slide, theme, total }: { slide: Slide; theme: DeckTheme; total: number }) {
  const isTitle = slide.kind === "title";
  return (
    <div className="flex flex-col gap-2">
      <div
        role="img"
        aria-label={`Preview of slide ${slide.position + 1}: ${slide.title || slide.kind_label}`}
        className="relative aspect-video w-full overflow-hidden rounded-lg border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-700"
      >
        <div className={cn("absolute inset-x-0 top-0 h-1.5", ACCENT[theme])} />
        <div className={cn("flex h-full flex-col", isTitle ? "justify-center" : "pt-2")}>
          <h3 className={cn("font-semibold text-slate-900", isTitle ? "text-2xl" : "text-lg")}>{slide.title || slide.kind_label}</h3>
          {slide.body && <p className="mt-2 whitespace-pre-line text-sm text-slate-600">{slide.body}</p>}
          {slide.bullets.length > 0 && (
            <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-700">
              {slide.bullets.map((b, i) => <li key={`${i}-${b}`}>{b}</li>)}
            </ul>
          )}
          {slide.kind === "table" && slide.table.headers && (
            <table className="mt-3 w-full text-left text-xs">
              <thead>
                <tr>{slide.table.headers.map((h, i) => <th key={`${i}-${h}`} className="border-b border-slate-300 py-1 pr-2 font-semibold">{h}</th>)}</tr>
              </thead>
              <tbody>
                {(slide.table.rows ?? []).map((row, i) => (
                  <tr key={i}>{row.map((c, j) => <td key={j} className="border-b border-slate-100 py-1 pr-2">{c}</td>)}</tr>
                ))}
              </tbody>
            </table>
          )}
          {slide.kind === "chart" && slide.chart.labels && (
            <ul className="mt-3 space-y-1 text-xs text-slate-700" aria-label="Chart data">
              {slide.chart.labels.map((l, i) => <li key={`${i}-${l}`}>{l}: {(slide.chart.values ?? [])[i]}</li>)}
            </ul>
          )}
        </div>
        <span className="absolute bottom-2 right-3 text-[10px] text-slate-400">{slide.position + 1} / {total}</span>
      </div>
      {slide.warnings.map((w) => (
        <p key={w} className="text-xs text-amber-700 dark:text-amber-300">{w}</p>
      ))}
    </div>
  );
}
