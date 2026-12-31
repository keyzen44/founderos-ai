import { useEffect, useState, type FormEvent } from "react";

import { assistApi } from "../../api/ai";
import { researchApi, type ResearchCatalogue, type ResearchReport, type ReportSummary, type SourceVerification } from "../../api/research";
import { NewResearchDialog } from "../../components/research/NewResearchDialog";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { Button, buttonClasses } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Input, Select, Textarea } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useToast } from "../../components/ui/Toast";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";

const VERIFY_TONE: Record<SourceVerification, BadgeTone> = { unverified: "neutral", link_opened: "info", checked: "success", not_found: "danger" };

export default function ResearchPage() {
  const { hasPermission } = useAuth();
  const canUse = hasPermission("research:manage");
  const { notify } = useToast();

  const [catalogue, setCatalogue] = useState<ResearchCatalogue | null>(null);
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [reports, setReports] = useState<ReportSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const refresh = () => setReloadKey((k) => k + 1);

  useEffect(() => {
    if (!canUse) return;
    researchApi.catalogue().then(setCatalogue).catch(() => undefined);
  }, [canUse]);

  useEffect(() => {
    if (!canUse) return;
    let active = true;
    setError(null);
    researchApi
      .list({ q: q || undefined, category: category || undefined })
      .then((items) => active && setReports(items))
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [canUse, q, category, reloadKey]);

  if (!canUse) {
    return (
      <>
        <PageHeader eyebrow="Research Assistant" title="Research" />
        <Alert tone="info" title="Research is not available for your role">Ask the founder or an executive assistant to run research for you.</Alert>
      </>
    );
  }

  return (
    <>
      <PageHeader
        eyebrow="Research Assistant"
        title="Research reports"
        description="Structured reports with sources you can check. FounderOS never invents a citation: every source is one you entered and verified."
        actions={<Button onClick={() => setCreating(true)}>New report</Button>}
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,300px)_minmax(0,1fr)]">
        <Card bodyClassName="p-0">
          <div className="flex flex-col gap-3 border-b border-slate-200 p-4 dark:border-slate-800">
            <Input label="Search titles" name="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} maxLength={120} />
            <Select label="Category" name="category" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">All categories</option>
              {catalogue?.categories.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
            </Select>
          </div>
          {error ? (
            <div className="p-4"><ErrorState title="Could not load reports" message={error} onRetry={refresh} /></div>
          ) : reports === null ? (
            <div className="p-4"><LoadingState label="Loading reports…" /></div>
          ) : reports.length === 0 ? (
            <div className="p-4"><EmptyState icon="book" title="No reports yet" description="Start a report from a research question." action={<Button size="sm" onClick={() => setCreating(true)}>New report</Button>} /></div>
          ) : (
            <ul aria-label="Research reports" className="divide-y divide-slate-100 dark:divide-slate-800">
              {reports.map((r) => (
                <li key={r.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(r.id)}
                    aria-current={r.id === selectedId ? "true" : undefined}
                    className={`flex w-full flex-col gap-0.5 px-4 py-3 text-left transition-colors hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none dark:hover:bg-slate-800/60 ${r.id === selectedId ? "bg-slate-50 dark:bg-slate-800/60" : ""}`}
                  >
                    <span className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{r.title}</span>
                    <span className="text-xs text-slate-500 dark:text-slate-400">{r.category_label} · {r.source_count} source{r.source_count === 1 ? "" : "s"}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {selectedId !== null ? (
          <ReportEditor
            key={selectedId}
            id={selectedId}
            catalogue={catalogue}
            onChanged={refresh}
            onDeleted={() => {
              setSelectedId(null);
              refresh();
              notify({ tone: "success", title: "Report deleted" });
            }}
            notify={notify}
          />
        ) : (
          <Card>
            <EmptyState icon="book" title="Select a report" description="Choose a report to edit its findings, add sources, or export it." />
          </Card>
        )}
      </div>

      <NewResearchDialog
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(r) => {
          setSelectedId(r.id);
          refresh();
          notify({ tone: "success", title: "Report created" });
        }}
      />
    </>
  );
}

function ReportEditor({
  id,
  catalogue,
  onChanged,
  onDeleted,
  notify,
}: {
  id: number;
  catalogue: ResearchCatalogue | null;
  onChanged: () => void;
  onDeleted: () => void;
  notify: (t: { tone?: "success" | "info" | "danger"; title: string; message?: string }) => void;
}) {
  const [report, setReport] = useState<ResearchReport | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [body, setBody] = useState("");
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [summary, setSummary] = useState<string | null>(null);
  const [summarising, setSummarising] = useState(false);
  const [summaryNote, setSummaryNote] = useState<string | null>(null);
  const [src, setSrc] = useState({ title: "", url: "", publisher: "", published_on: "", notes: "" });
  const [srcError, setSrcError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoadError(null);
    researchApi
      .get(id)
      .then((r) => {
        if (!active) return;
        setReport(r);
        setBody(r.body);
        setTitle(r.title);
      })
      .catch((err) => active && setLoadError(describeError(err)));
    return () => {
      active = false;
    };
  }, [id]);

  if (loadError) return <Card><ErrorState title="Could not open this report" message={loadError} /></Card>;
  if (!report) return <Card><LoadingState label="Opening report…" /></Card>;

  const dirty = body !== report.body || title !== report.title;

  function apply(r: ResearchReport) {
    setReport(r);
    setBody(r.body);
    setTitle(r.title);
    onChanged();
  }

  async function save() {
    setSaving(true);
    setError(null);
    try {
      apply(await researchApi.update(id, { title, body }));
      notify({ tone: "success", title: "Report saved" });
    } catch (err) {
      setError(describeError(err));
    } finally {
      setSaving(false);
    }
  }

  async function run() {
    setRunning(true);
    setError(null);
    try {
      const res = await researchApi.run(id);
      apply(res.report);
    } catch (err) {
      setError(describeError(err));
    } finally {
      setRunning(false);
    }
  }

  async function addSource(e: FormEvent) {
    e.preventDefault();
    setSrcError(null);
    try {
      apply(await researchApi.addSource(id, src));
      setSrc({ title: "", url: "", publisher: "", published_on: "", notes: "" });
    } catch (err) {
      setSrcError(describeError(err));
    }
  }

  async function setVerification(sourceId: number, verification: SourceVerification) {
    try {
      apply(await researchApi.updateSource(id, sourceId, { verification }));
    } catch (err) {
      setError(describeError(err));
    }
  }

  async function removeSource(sourceId: number) {
    try {
      apply(await researchApi.removeSource(id, sourceId));
    } catch (err) {
      setError(describeError(err));
    }
  }

  const lastRun = report.runs[0];
  const live = report.live_research === "configured";

  const summarise = async () => {
    setSummarising(true);
    setSummaryNote(null);
    try {
      const result = await assistApi.researchSummary(id);
      if (result.status === "completed" && typeof result.data === "string") setSummary(result.data);
      else setSummaryNote(result.status === "unavailable" ? result.reason : "The assistant did not return a summary.");
    } catch (err) {
      setSummaryNote(describeError(err));
    } finally {
      setSummarising(false);
    }
  };

  return (
    <Card
      title={report.title}
      description={`${report.category_label} · ${report.depth} depth · ${report.report_format} · ${report.verified_count} of ${report.sources.length} source${report.sources.length === 1 ? "" : "s"} checked`}
      actions={
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" onClick={() => void summarise()} loading={summarising}>Summarise with AI</Button>
          <a className={buttonClasses({ variant: "secondary", size: "sm" })} href={researchApi.exportUrl(id, "docx")} download>DOCX</a>
          <a className={buttonClasses({ variant: "secondary", size: "sm" })} href={researchApi.exportUrl(id, "pdf")} download>PDF</a>
          <Button size="sm" variant="danger" onClick={() => setDeleting(true)}>Delete</Button>
        </div>
      }
    >
      <div className="flex flex-col gap-5">
        {error && <Alert tone="danger" title="Something went wrong">{error}</Alert>}
        {summary && (
          <Alert tone="info" title="AI summary (review before use)">
            <span className="whitespace-pre-wrap">{summary}</span>
            <span className="mt-2 block"><Button size="sm" variant="ghost" onClick={() => setSummary(null)}>Hide</Button></span>
          </Alert>
        )}
        {summaryNote && <Alert tone="warning" title="No summary">{summaryNote}</Alert>}

        <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-700">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-slate-900 dark:text-slate-100">Live research</p>
              <p className="text-xs text-slate-500 dark:text-slate-400">{live ? "A provider is configured." : "Live research unavailable: no provider is configured on this server."}</p>
            </div>
            <Button variant="secondary" size="sm" onClick={run} loading={running}>Run live research</Button>
          </div>
          {lastRun && (
            <Alert tone={lastRun.status === "unavailable" ? "warning" : "success"} title={lastRun.status === "unavailable" ? "Live research unavailable" : "Research completed"} className="mt-3">
              {lastRun.reason}
            </Alert>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-[1fr_auto]">
          <Input label="Title" name="title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} />
          <div className="flex items-end gap-2">
            <Button onClick={save} loading={saving} disabled={!dirty}>Save</Button>
          </div>
        </div>
        <Textarea
          label="Findings"
          name="body"
          value={body}
          onChange={(e) => setBody(e.target.value)}
          rows={12}
          maxLength={50000}
          className="font-mono text-[13px]"
          hint="Write the findings by hand. Use # for headings and - for bullet points. Each claim should point to a source below."
        />

        <section aria-labelledby="sources-heading" className="flex flex-col gap-3">
          <h3 id="sources-heading" className="text-sm font-semibold text-slate-900 dark:text-slate-100">Sources</h3>
          {report.sources.length === 0 ? (
            <p className="text-xs text-slate-500 dark:text-slate-400">No sources yet. Add the pages you read, with their links.</p>
          ) : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">
              {report.sources.map((s) => (
                <li key={s.id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-900 dark:text-slate-100">{s.title}</p>
                    <p className="truncate text-xs text-slate-500 dark:text-slate-400">
                      {[s.publisher, s.published_on].filter(Boolean).join(" · ")}{s.publisher || s.published_on ? " · " : ""}
                      <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-indigo-700 underline dark:text-indigo-300">{s.url}</a>
                    </p>
                    {s.notes && <p className="text-xs text-slate-600 dark:text-slate-300">{s.notes}</p>}
                    <Badge tone={VERIFY_TONE[s.verification]} className="mt-1">{s.verification_label}</Badge>
                  </div>
                  <div className="flex items-center gap-2">
                    <Select label="Check" name={`verify-${s.id}`} value={s.verification} onChange={(e) => setVerification(s.id, e.target.value as SourceVerification)} className="min-w-[180px]">
                      {(catalogue?.verification ?? []).map((v) => <option key={v.key} value={v.key}>{v.label}</option>)}
                    </Select>
                    <Button variant="ghost" size="sm" onClick={() => removeSource(s.id)} aria-label={`Remove source ${s.title}`}>Remove</Button>
                  </div>
                </li>
              ))}
            </ul>
          )}

          <form onSubmit={addSource} className="grid gap-3 rounded-lg border border-dashed border-slate-300 p-4 sm:grid-cols-2 dark:border-slate-700" noValidate>
            <p className="sm:col-span-2 text-sm font-medium text-slate-700 dark:text-slate-200">Add a source you read</p>
            {srcError && <div className="sm:col-span-2"><Alert tone="danger" title="Could not add the source">{srcError}</Alert></div>}
            <Input label="Title" name="src_title" value={src.title} onChange={(e) => setSrc({ ...src, title: e.target.value })} maxLength={200} />
            <Input label="Link" name="src_url" type="url" value={src.url} onChange={(e) => setSrc({ ...src, url: e.target.value })} maxLength={2000} hint="Full link starting with https://" />
            <Input label="Publisher" name="src_publisher" value={src.publisher} onChange={(e) => setSrc({ ...src, publisher: e.target.value })} maxLength={120} />
            <Input label="Published" name="src_published" type="date" value={src.published_on} onChange={(e) => setSrc({ ...src, published_on: e.target.value })} />
            <div className="sm:col-span-2">
              <Input label="Notes" name="src_notes" value={src.notes} onChange={(e) => setSrc({ ...src, notes: e.target.value })} maxLength={500} />
            </div>
            <div className="sm:col-span-2">
              <Button type="submit" variant="secondary" disabled={!src.title.trim() || !src.url.trim()}>Add source</Button>
            </div>
          </form>
        </section>

        {report.runs.length > 0 && (
          <section aria-labelledby="history-heading">
            <h3 id="history-heading" className="mb-2 text-sm font-semibold text-slate-900 dark:text-slate-100">Research history</h3>
            <ul className="space-y-1 text-xs text-slate-500 dark:text-slate-400">
              {report.runs.map((r) => (
                <li key={r.id}>{r.created_at ? new Date(r.created_at).toLocaleString() : ""} · {r.status === "unavailable" ? "Unavailable" : r.status} · “{r.query}”</li>
              ))}
            </ul>
          </section>
        )}
      </div>

      <ConfirmDialog
        open={deleting}
        title="Delete this report?"
        message="The report and its sources will be removed from your list."
        confirmLabel="Delete"
        tone="danger"
        onConfirm={async () => {
          try {
            await researchApi.remove(id);
            onDeleted();
          } catch (err) {
            setError(describeError(err));
          } finally {
            setDeleting(false);
          }
        }}
        onCancel={() => setDeleting(false)}
      />
    </Card>
  );
}
