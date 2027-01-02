import { useEffect, useState } from "react";

import { reportsApi, type Report, type ReportFormat, type ReportTypeInfo } from "../../api/reports";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Button, buttonClasses } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Input } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { cn } from "../../lib/cn";
import { describeError } from "../../lib/formErrors";

const FORMATS: { key: ReportFormat; label: string }[] = [
  { key: "xlsx", label: "Excel" },
  { key: "pdf", label: "PDF" },
  { key: "docx", label: "Word" },
];

export default function ReportsPage() {
  const [types, setTypes] = useState<ReportTypeInfo[] | null>(null);
  const [typesError, setTypesError] = useState<string | null>(null);
  const [type, setType] = useState("task_overview");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    reportsApi
      .types()
      .then((t) => active && setTypes(t))
      .catch((err) => active && setTypesError(describeError(err)));
    return () => {
      active = false;
    };
  }, []);

  const rangeError = dateFrom && dateTo && dateFrom > dateTo ? "The start date must be before the end date." : null;

  useEffect(() => {
    if (rangeError) return;
    let active = true;
    setLoading(true);
    setRunError(null);
    reportsApi
      .run(type, { date_from: dateFrom || undefined, date_to: dateTo || undefined })
      .then((r) => active && setReport(r))
      .catch((err) => active && setRunError(describeError(err)))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
    // rangeError is derived from dateFrom/dateTo, so they are the real dependencies.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [type, dateFrom, dateTo, reloadKey]);

  const exportRange = { date_from: dateFrom || undefined, date_to: dateTo || undefined };
  const maxCount = Math.max(1, ...(report?.chart?.items.map((i) => i.count) ?? [0]));

  return (
    <>
      <PageHeader
        eyebrow="Reports"
        title="Reports"
        description="Built from your stored data. Leave the dates empty to see the last 30 days in your time zone."
      />

      <div className="grid gap-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <nav aria-label="Report types" className="flex flex-col gap-1">
          {typesError && <ErrorState message={typesError} />}
          {(types ?? []).map((t) => (
            <button
              key={t.key}
              type="button"
              aria-current={type === t.key ? "page" : undefined}
              onClick={() => setType(t.key)}
              className={cn(
                "rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
                type === t.key
                  ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-200"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800",
              )}
            >
              {t.label}
            </button>
          ))}
        </nav>

        <div className="flex min-w-0 flex-col gap-6">
          <Card>
            <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
              <Input label="From" name="date_from" type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} error={rangeError} />
              <Input label="To" name="date_to" type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
              <Button variant="ghost" onClick={() => { setDateFrom(""); setDateTo(""); }}>
                Last 30 days
              </Button>
            </div>
            <div className="mt-5 flex flex-wrap gap-2" aria-label="Export">
              {FORMATS.map((f) => (
                <a
                  key={f.key}
                  href={report ? reportsApi.exportUrl(type, f.key, exportRange) : undefined}
                  aria-disabled={!report?.available || undefined}
                  className={cn(buttonClasses({ variant: "secondary", size: "sm" }), !report?.available && "pointer-events-none opacity-50")}
                  download
                >
                  Export {f.label}
                </a>
              ))}
            </div>
          </Card>

          {loading && <LoadingState label="Building report" />}
          {runError && <ErrorState message={runError} onRetry={() => setReloadKey((k) => k + 1)} />}

          {!loading && report && (
            <>
              <p className="text-sm text-slate-500 dark:text-slate-400">
                <span className="font-medium text-slate-700 dark:text-slate-200">{report.title}</span> · {report.period.from} to {report.period.to} ({report.period.timezone})
              </p>

              {!report.available ? (
                <Alert tone="info" title="Not available for your role">{report.unavailable_reason}</Alert>
              ) : (
                <>
                  <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                    {report.cards.map((c) => (
                      <Card key={c.label}>
                        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{c.label}</p>
                        <p className="mt-2 text-2xl font-semibold text-slate-900 dark:text-white">{c.value}</p>
                      </Card>
                    ))}
                  </div>

                  {report.chart && (
                    <Card title={report.chart.title}>
                      {report.chart.items.length === 0 ? (
                        <p className="text-sm text-slate-500">No data in this period.</p>
                      ) : (
                        <ul className="flex flex-col gap-2" aria-label={report.chart.title}>
                          {report.chart.items.map((item) => (
                            <li key={item.label} className="grid grid-cols-[minmax(6rem,12rem)_1fr_3rem] items-center gap-3 text-sm">
                              <span className="truncate text-slate-700 dark:text-slate-200">{item.label}</span>
                              <span className="h-3 overflow-hidden rounded bg-slate-100 dark:bg-slate-800">
                                <span className="block h-full rounded bg-indigo-500" style={{ width: `${(item.count / maxCount) * 100}%` }} />
                              </span>
                              <span className="text-right font-medium tabular-nums text-slate-700 dark:text-slate-200">{item.count}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </Card>
                  )}

                  {report.tables.map((t) => (
                    <Card key={t.title} title={t.title} bodyClassName="overflow-x-auto">
                      {t.rows.length === 0 ? (
                        <EmptyState title="Nothing to show" description="No rows in this period." />
                      ) : (
                        <table className="min-w-full text-left text-sm">
                          <caption className="sr-only">{t.title}</caption>
                          <thead>
                            <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500 dark:border-slate-800">
                              {t.headers.map((h) => (
                                <th key={h} scope="col" className="px-3 py-2 font-semibold">{h}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {t.rows.map((row, i) => (
                              <tr key={i} className="border-b border-slate-100 dark:border-slate-800/70">
                                {row.map((cell, j) => (
                                  <td key={j} className="px-3 py-2 text-slate-700 dark:text-slate-200">{cell ?? ""}</td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                      {t.truncated && <p className="mt-2 text-xs text-slate-500">Showing the first rows only. Export for the full list.</p>}
                    </Card>
                  ))}
                </>
              )}
            </>
          )}
        </div>
      </div>
    </>
  );
}
