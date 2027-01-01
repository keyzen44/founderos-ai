import { useEffect, useMemo, useState } from "react";

import { trackersApi, type CellValue, type TrackerColumn, type TrackerDetail, type TrackerQuery, type TrackerRowData, type TrackerSummaryInfo } from "../../api/trackers";
import { NewTrackerDialog } from "../../components/trackers/NewTrackerDialog";
import { RowDialog } from "../../components/trackers/RowDialog";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button, buttonClasses } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Input, Select } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useToast } from "../../components/ui/Toast";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";

function display(v: CellValue | undefined, type: TrackerColumn["type"]): string {
  if (v === null || v === undefined || v === "") return "";
  if (type === "checkbox") return v ? "Yes" : "No";
  if (type === "number") return Number(v).toLocaleString(undefined, { maximumFractionDigits: 2 });
  return String(v);
}

export default function ExcelPage() {
  const { hasPermission } = useAuth();
  const canUse = hasPermission("spreadsheets:manage");
  const { notify } = useToast();

  const [trackers, setTrackers] = useState<TrackerSummaryInfo[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const refreshList = () => setReloadKey((k) => k + 1);

  useEffect(() => {
    if (!canUse) return;
    let active = true;
    setListError(null);
    trackersApi
      .list()
      .then((items) => active && setTrackers(items))
      .catch((err) => active && setListError(describeError(err)));
    return () => {
      active = false;
    };
  }, [canUse, reloadKey]);

  if (!canUse) {
    return (
      <>
        <PageHeader eyebrow="Excel Manager" title="Trackers" />
        <Alert tone="info" title="Trackers are not available for your role">Ask the founder or an executive assistant to share the data you need.</Alert>
      </>
    );
  }

  return (
    <>
      <PageHeader
        eyebrow="Excel Manager"
        title="Trackers"
        description="Track pipelines, budgets and milestones in tables. Import spreadsheets, filter and sort, and export to Excel."
        actions={<Button onClick={() => setCreating(true)}>New tracker</Button>}
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,280px)_minmax(0,1fr)]">
        <Card bodyClassName="p-0">
          {listError ? (
            <div className="p-4"><ErrorState title="Could not load trackers" message={listError} onRetry={refreshList} /></div>
          ) : trackers === null ? (
            <div className="p-4"><LoadingState label="Loading trackers…" /></div>
          ) : trackers.length === 0 ? (
            <div className="p-4"><EmptyState icon="table" title="No trackers yet" description="Create one from a template or import a spreadsheet." action={<Button size="sm" onClick={() => setCreating(true)}>New tracker</Button>} /></div>
          ) : (
            <ul aria-label="Trackers" className="divide-y divide-slate-100 dark:divide-slate-800">
              {trackers.map((t) => (
                <li key={t.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(t.id)}
                    aria-current={t.id === selectedId ? "true" : undefined}
                    className={`flex w-full flex-col gap-0.5 px-4 py-3 text-left transition-colors hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none dark:hover:bg-slate-800/60 ${t.id === selectedId ? "bg-slate-50 dark:bg-slate-800/60" : ""}`}
                  >
                    <span className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{t.name}</span>
                    <span className="text-xs text-slate-500 dark:text-slate-400">{t.row_count} row{t.row_count === 1 ? "" : "s"}{t.source_filename ? ` · from ${t.source_filename}` : ""}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {selectedId !== null ? (
          <TrackerView
            key={selectedId}
            id={selectedId}
            notify={notify}
            onDeleted={() => {
              setSelectedId(null);
              refreshList();
              notify({ tone: "success", title: "Tracker deleted" });
            }}
          />
        ) : (
          <Card>
            <EmptyState icon="table" title="Select a tracker" description="Choose a tracker on the left to view, filter and edit its rows." />
          </Card>
        )}
      </div>

      <NewTrackerDialog
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(t) => {
          setSelectedId(t.id);
          refreshList();
          notify({ tone: "success", title: "Tracker created" });
        }}
      />
    </>
  );
}

function TrackerView({ id, notify, onDeleted }: { id: number; notify: (t: { tone?: "success" | "info" | "danger"; title: string; message?: string }) => void; onDeleted: () => void }) {
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [filterKey, setFilterKey] = useState("");
  const [filterValue, setFilterValue] = useState("");
  const [overdue, setOverdue] = useState(false);
  const [sort, setSort] = useState("");
  const [desc, setDesc] = useState(false);
  const [chartBy, setChartBy] = useState("");
  const [data, setData] = useState<TrackerDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [editing, setEditing] = useState<{ row: TrackerRowData | null } | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deletingRow, setDeletingRow] = useState<number | null>(null);

  useEffect(() => {
    const t = window.setTimeout(() => setDebounced(search), 250);
    return () => window.clearTimeout(t);
  }, [search]);

  const query: TrackerQuery = useMemo(
    () => ({ q: debounced || undefined, filter_key: filterKey || undefined, filter_value: filterKey && filterValue ? filterValue : undefined, overdue, sort: sort || undefined, desc, chart_by: chartBy || undefined }),
    [debounced, filterKey, filterValue, overdue, sort, desc, chartBy],
  );

  useEffect(() => {
    let active = true;
    setError(null);
    trackersApi
      .get(id, query)
      .then((d) => active && setData(d))
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [id, query, reloadKey]);

  const refresh = () => setReloadKey((k) => k + 1);

  if (error) return <Card><ErrorState title="Could not open this tracker" message={error} onRetry={refresh} /></Card>;
  if (!data) return <Card><LoadingState label="Opening tracker…" /></Card>;

  const cols = data.tracker.columns;
  const labelOf = (key: string) => cols.find((c) => c.key === key)?.label ?? key;
  const chartable = cols.filter((c) => c.type === "select" || c.type === "text");
  const filterCol = cols.find((c) => c.key === filterKey);
  const numberCols = cols.filter((c) => c.type === "number");
  const maxChart = Math.max(1, ...data.summary.chart.map((c) => c.count));

  async function removeRow(rowId: number) {
    try {
      await trackersApi.deleteRow(id, rowId);
      refresh();
      notify({ tone: "success", title: "Row deleted" });
    } catch (err) {
      notify({ tone: "danger", title: "Could not delete the row", message: describeError(err) });
    } finally {
      setDeletingRow(null);
    }
  }

  return (
    <Card
      title={data.tracker.name}
      description={`${data.tracker.template_key ? "From a template" : `Imported${data.tracker.source_filename ? ` from ${data.tracker.source_filename}` : ""}`} · today is ${data.today}`}
      actions={
        <div className="flex flex-wrap gap-2">
          <a className={buttonClasses({ variant: "secondary", size: "sm" })} href={trackersApi.exportUrl(id)} download>Export Excel</a>
          <Button size="sm" onClick={() => setEditing({ row: null })}>Add row</Button>
          <Button size="sm" variant="danger" onClick={() => setDeleting(true)}>Delete</Button>
        </div>
      }
    >
      <div className="flex flex-col gap-5">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Rows shown" value={String(data.summary.row_count)} />
          <Stat label="Overdue" value={String(data.summary.overdue_count)} tone={data.summary.overdue_count > 0 ? "danger" : undefined} />
          {numberCols.slice(0, 2).map((c) => (
            <Stat key={c.key} label={`Total ${c.label.toLowerCase()}`} value={(data.summary.totals[c.key] ?? 0).toLocaleString(undefined, { maximumFractionDigits: 2 })} />
          ))}
        </div>

        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          <Input label="Search" name="q" type="search" value={search} onChange={(e) => setSearch(e.target.value)} maxLength={120} />
          <div className="flex gap-2">
            <Select label="Filter column" name="filter_key" value={filterKey} onChange={(e) => { setFilterKey(e.target.value); setFilterValue(""); }}>
              <option value="">No filter</option>
              {cols.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
            </Select>
            {filterCol && (
              filterCol.type === "select" || filterCol.type === "checkbox" ? (
                <Select label="Value" name="filter_value" value={filterValue} onChange={(e) => setFilterValue(e.target.value)}>
                  <option value="">Any</option>
                  {(filterCol.type === "checkbox" ? ["yes", "no"] : filterCol.options).map((o) => <option key={o} value={o}>{o}</option>)}
                </Select>
              ) : (
                <Input label="Value" name="filter_value" value={filterValue} onChange={(e) => setFilterValue(e.target.value)} maxLength={120} />
              )
            )}
          </div>
          <Select label="Sort by" name="sort" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="">Original order</option>
            {cols.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
          </Select>
          <Select label="Order" name="desc" value={desc ? "desc" : "asc"} onChange={(e) => setDesc(e.target.value === "desc")}>
            <option value="asc">Ascending</option>
            <option value="desc">Descending</option>
          </Select>
          <Select label="Chart by" name="chart_by" value={chartBy} onChange={(e) => setChartBy(e.target.value)}>
            <option value="">No chart</option>
            {chartable.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
          </Select>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-200">
          <input type="checkbox" checked={overdue} onChange={(e) => setOverdue(e.target.checked)} />
          Show only overdue rows
        </label>

        {chartBy && (
          <div aria-label="Chart" className="flex flex-col gap-2">
            <p className="text-sm font-medium text-slate-700 dark:text-slate-200">Rows by {labelOf(chartBy).toLowerCase()}</p>
            {data.summary.chart.length === 0 ? (
              <p className="text-xs text-slate-500">No rows to chart.</p>
            ) : data.summary.chart.map((c) => (
              <div key={c.label} className="flex items-center gap-3 text-xs">
                <span className="w-32 truncate text-slate-600 dark:text-slate-300">{c.label}</span>
                <span className="h-3 flex-1 rounded bg-slate-100 dark:bg-slate-800">
                  <span className="block h-3 rounded bg-indigo-500" style={{ width: `${(c.count / maxChart) * 100}%` }} />
                </span>
                <span className="w-8 text-right tabular-nums text-slate-600 dark:text-slate-300">{c.count}</span>
              </div>
            ))}
          </div>
        )}

        {data.rows.length === 0 ? (
          <EmptyState icon="table" title="No rows match" description={data.summary.row_count === 0 && !search && !filterKey && !overdue ? "Add the first row to start tracking." : "Try a different search or filter."} />
        ) : (
          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700">
            <table className="min-w-full text-left text-sm">
              <caption className="sr-only">{data.tracker.name} rows</caption>
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500 dark:bg-slate-800/60 dark:text-slate-400">
                <tr>
                  {cols.map((c) => <th key={c.key} scope="col" className="px-3 py-2 font-medium">{c.label}</th>)}
                  <th scope="col" className="px-3 py-2 font-medium"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.rows.map((r) => (
                  <tr key={r.id} className={r.overdue ? "bg-rose-50/70 dark:bg-rose-500/10" : ""}>
                    {cols.map((c, i) => (
                      <td key={c.key} className="max-w-[260px] truncate px-3 py-2 text-slate-700 dark:text-slate-200">
                        {i === 0 ? (
                          <span className="flex items-center gap-2">
                            <button type="button" className="truncate text-left font-medium text-indigo-700 hover:underline dark:text-indigo-300" onClick={() => setEditing({ row: r })}>
                              {display(r.values[c.key], c.type) || "—"}
                            </button>
                            {r.overdue && <Badge tone="danger">Overdue</Badge>}
                          </span>
                        ) : (
                          display(r.values[c.key], c.type)
                        )}
                      </td>
                    ))}
                    <td className="px-3 py-2 text-right">
                      <Button variant="ghost" size="sm" onClick={() => setDeletingRow(r.id)} aria-label={`Delete row ${display(r.values[cols[0]?.key], cols[0]?.type ?? "text")}`}>Delete</Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {editing && (
        <RowDialog
          open
          onClose={() => setEditing(null)}
          onSaved={() => { refresh(); notify({ tone: "success", title: editing.row ? "Row saved" : "Row added" }); }}
          trackerId={id}
          columns={cols}
          row={editing.row}
        />
      )}
      <ConfirmDialog
        open={deletingRow !== null}
        title="Delete this row?"
        message="The row will be removed from the tracker."
        confirmLabel="Delete row"
        tone="danger"
        onConfirm={() => deletingRow !== null && removeRow(deletingRow)}
        onCancel={() => setDeletingRow(null)}
      />
      <ConfirmDialog
        open={deleting}
        title="Delete this tracker?"
        message={`"${data.tracker.name}" and its ${data.tracker.row_count} rows will be removed from your list.`}
        confirmLabel="Delete tracker"
        tone="danger"
        onConfirm={async () => {
          try {
            await trackersApi.remove(id);
            onDeleted();
          } catch (err) {
            notify({ tone: "danger", title: "Could not delete", message: describeError(err) });
          } finally {
            setDeleting(false);
          }
        }}
        onCancel={() => setDeleting(false)}
      />
    </Card>
  );
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: "danger" }) {
  return (
    <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-700">
      <p className="text-xs text-slate-500 dark:text-slate-400">{label}</p>
      <p className={`mt-1 text-lg font-semibold tabular-nums ${tone === "danger" ? "text-rose-600 dark:text-rose-400" : "text-slate-900 dark:text-slate-100"}`}>{value}</p>
    </div>
  );
}
