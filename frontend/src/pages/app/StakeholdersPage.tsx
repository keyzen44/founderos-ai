import { useEffect, useState } from "react";

import { stakeholdersApi, CATEGORY_LABELS, REQUEST_STATUS_LABELS, type AttentionItem, type Category, type Project, type SRequest, type Stakeholder } from "../../api/stakeholders";
import { StakeholderDialog } from "../../components/stakeholders/StakeholderDialog";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Input, Select, Textarea } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useToast } from "../../components/ui/Toast";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";
import { formatDue } from "../../lib/dates";

const SEVERITY_TONE: Record<AttentionItem["severity"], BadgeTone> = { high: "danger", medium: "warning", low: "neutral" };

export default function StakeholdersPage() {
  const { hasPermission } = useAuth();
  const canRead = hasPermission("stakeholders:read");
  return canRead ? <FounderView /> : <RespondView />;
}

// --- founder and assistant ---------------------------------------------------

function FounderView() {
  const { hasPermission } = useAuth();
  const { notify } = useToast();
  const canManage = hasPermission("stakeholders:manage");
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [items, setItems] = useState<Stakeholder[] | null>(null);
  const [attention, setAttention] = useState<{ items: AttentionItem[]; total: number } | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [selected, setSelected] = useState<Stakeholder | null>(null);
  const [creating, setCreating] = useState(false);
  const [newProject, setNewProject] = useState("");

  useEffect(() => {
    let active = true;
    setError(null);
    stakeholdersApi
      .list({ q: q || undefined, category: category || undefined })
      .then((res) => active && setItems(res))
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [q, category, reloadKey]);

  useEffect(() => {
    stakeholdersApi.attention().then(setAttention).catch(() => setAttention({ items: [], total: 0 }));
    stakeholdersApi.projects().then(setProjects).catch(() => setProjects([]));
  }, [reloadKey]);

  const refresh = () => setReloadKey((k) => k + 1);
  const addProject = async () => {
    if (!newProject.trim()) return;
    try {
      await stakeholdersApi.createProject({ name: newProject.trim() });
      setNewProject("");
      refresh();
      notify({ tone: "success", title: "Project added" });
    } catch (err) {
      notify({ tone: "danger", title: "Could not add the project", message: describeError(err) });
    }
  };

  const dialogOpen = creating || selected !== null;

  return (
    <>
      <PageHeader
        eyebrow="Stakeholders"
        title="Stakeholders and attention"
        description="Investors, customers, partners and advisers, with their requests and history."
        actions={canManage ? <Button onClick={() => setCreating(true)}>New stakeholder</Button> : undefined}
      />

      <div className="mb-5 grid gap-5 lg:grid-cols-3">
        <Card title="Needs your attention" description={attention ? `${attention.total} item${attention.total === 1 ? "" : "s"}` : undefined} className="lg:col-span-2">
          {attention === null ? (
            <LoadingState label="Checking…" />
          ) : attention.items.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-slate-400">Nothing needs attention right now.</p>
          ) : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">
              {attention.items.slice(0, 8).map((i) => (
                <li key={`${i.kind}-${i.entity_id}`} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                  <span className="text-slate-800 dark:text-slate-200">{i.message}</span>
                  <Badge tone={SEVERITY_TONE[i.severity]}>{i.severity}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Projects" description="Group stakeholders by the work they relate to.">
          <ul className="mb-3 flex flex-col gap-1.5 text-sm text-slate-700 dark:text-slate-200">
            {projects.length === 0 && <li className="text-slate-500">No projects yet.</li>}
            {projects.map((p) => <li key={p.id}>{p.name} <span className="text-xs text-slate-500">· {p.status}</span></li>)}
          </ul>
          {canManage && (
            <div className="flex gap-2">
              <Input label="New project" name="project_name" value={newProject} onChange={(e) => setNewProject(e.target.value)} maxLength={120} containerClassName="flex-1" />
              <Button size="sm" variant="secondary" className="mt-6" onClick={() => void addProject()} disabled={!newProject.trim()}>Add</Button>
            </div>
          )}
        </Card>
      </div>

      <Card bodyClassName="p-0">
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-end dark:border-slate-800">
          <div className="flex-1">
            <Input label="Search" name="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name, organisation or role" maxLength={120} />
          </div>
          <div className="w-full sm:w-52">
            <Select label="Category" name="category" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">All categories</option>
              {(Object.keys(CATEGORY_LABELS) as Category[]).map((c) => <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>)}
            </Select>
          </div>
        </div>

        {error ? (
          <div className="p-4"><ErrorState title="Could not load stakeholders" message={error} onRetry={refresh} /></div>
        ) : items === null ? (
          <div className="p-4"><LoadingState label="Loading stakeholders…" /></div>
        ) : items.length === 0 ? (
          <div className="p-4">
            <EmptyState icon="meetings" title="No stakeholders found" description={q || category ? "Nothing matches these filters." : "Add the people and organisations you work with."} action={canManage && !q && !category ? <Button size="sm" onClick={() => setCreating(true)}>New stakeholder</Button> : undefined} />
          </div>
        ) : (
          <ul aria-label="Stakeholders" className="divide-y divide-slate-100 dark:divide-slate-800">
            {items.map((s) => (
              <li key={s.id}>
                <button type="button" onClick={() => setSelected(s)} className="flex w-full flex-col gap-1 px-4 py-3 text-left transition-colors hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none dark:hover:bg-slate-800/60 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{s.name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {[s.role_title, s.organization].filter(Boolean).join(" · ") || "No organisation recorded"}
                      {s.project ? ` · ${s.project.name}` : ""}
                      {s.last_contact_at ? ` · last contact ${formatDue(s.last_contact_at.slice(0, 16))}` : ""}
                    </p>
                  </div>
                  <Badge tone="indigo">{CATEGORY_LABELS[s.category]}</Badge>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <StakeholderDialog
        open={dialogOpen}
        onClose={() => {
          setCreating(false);
          setSelected(null);
        }}
        onChanged={refresh}
        stakeholder={creating ? null : selected}
        projects={projects}
      />
    </>
  );
}

// --- team members: only their own requests -----------------------------------

function RespondView() {
  const { hasPermission } = useAuth();
  const { notify } = useToast();
  const canRespond = hasPermission("stakeholder_requests:respond");
  const [items, setItems] = useState<SRequest[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [drafts, setDrafts] = useState<Record<number, string>>({});

  useEffect(() => {
    setError(null);
    stakeholdersApi
      .requests({ mine: true })
      .then(setItems)
      .catch((err) => setError(describeError(err)));
  }, [reloadKey]);

  const send = async (r: SRequest) => {
    const text = (drafts[r.id] ?? "").trim();
    if (!text) return;
    try {
      await stakeholdersApi.respond(r.id, text);
      notify({ tone: "success", title: "Response sent" });
      setDrafts((d) => ({ ...d, [r.id]: "" }));
      setReloadKey((k) => k + 1);
    } catch (err) {
      notify({ tone: "danger", title: "Could not send", message: describeError(err) });
    }
  };

  return (
    <>
      <PageHeader eyebrow="Requests" title="Requests for you" description="Stakeholder requests assigned to you. Reply here and the founder will see it." />
      {!canRespond && <Alert tone="info">Your role does not include responding to requests.</Alert>}
      <Card bodyClassName="p-0">
        {error ? (
          <div className="p-4"><ErrorState title="Could not load requests" message={error} onRetry={() => setReloadKey((k) => k + 1)} /></div>
        ) : items === null ? (
          <div className="p-4"><LoadingState label="Loading requests…" /></div>
        ) : items.length === 0 ? (
          <div className="p-4"><EmptyState icon="meetings" title="Nothing assigned to you" description="When the founder assigns a stakeholder request to you, it appears here." /></div>
        ) : (
          <ul className="divide-y divide-slate-100 dark:divide-slate-800">
            {items.map((r) => (
              <li key={r.id} className="flex flex-col gap-2 px-4 py-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium text-slate-900 dark:text-slate-100">{r.title}</p>
                    <p className="text-xs text-slate-500">{r.stakeholder.name}{r.due_local ? ` · due ${r.due_local.replace("T", " ")}` : ""}{r.is_overdue ? " · overdue" : ""}</p>
                  </div>
                  <Badge tone={r.status === "responded" ? "success" : "warning"}>{REQUEST_STATUS_LABELS[r.status]}</Badge>
                </div>
                {r.response && <p className="rounded-md bg-slate-50 p-2 text-sm text-slate-700 dark:bg-navy-950 dark:text-slate-300">{r.response}</p>}
                {canRespond && r.status !== "closed" && (
                  <div className="flex flex-col gap-2">
                    <Textarea label={r.response ? "Update your response" : "Your response"} name={`resp-${r.id}`} rows={2} maxLength={5000} value={drafts[r.id] ?? ""} onChange={(e) => setDrafts((d) => ({ ...d, [r.id]: e.target.value }))} />
                    <Button size="sm" className="self-start" onClick={() => void send(r)} disabled={!(drafts[r.id] ?? "").trim()}>Send response</Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
