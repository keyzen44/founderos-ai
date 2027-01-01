import { useEffect, useState } from "react";

import { emailsApi, type EmailDraft, type EmailStatus } from "../../api/emails";
import { NewDraftDialog } from "../../components/email/NewDraftDialog";
import { PageHeader } from "../../components/shared/PageHeader";
import { Alert } from "../../components/ui/Alert";
import { Badge, type BadgeTone } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Input, Select, Textarea } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/States";
import { LoadingState } from "../../components/ui/Spinner";
import { useToast } from "../../components/ui/Toast";
import { useAuth } from "../../lib/AuthContext";
import { describeError } from "../../lib/formErrors";

const STATUS_TONE: Record<EmailStatus, BadgeTone> = { draft: "info", confirmed: "success" };
const STATUS_LABEL: Record<EmailStatus, string> = { draft: "Draft", confirmed: "Approved, not sent" };

export default function EmailPage() {
  const { hasPermission } = useAuth();
  const canDraft = hasPermission("communications:draft");
  const { notify } = useToast();

  const [status, setStatus] = useState("");
  const [drafts, setDrafts] = useState<EmailDraft[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let active = true;
    setError(null);
    emailsApi
      .list({ status: status || undefined })
      .then((items) => active && setDrafts(items))
      .catch((err) => active && setError(describeError(err)));
    return () => {
      active = false;
    };
  }, [status, reloadKey]);

  const refresh = () => setReloadKey((k) => k + 1);
  const selected = drafts?.find((d) => d.id === selectedId) ?? null;

  return (
    <>
      <PageHeader
        eyebrow="Email Assistant"
        title="Email drafts"
        description="Build a message from a template, edit it, and record approval. FounderOS never sends email; copy the approved text into your mail client."
        actions={canDraft ? <Button onClick={() => setCreating(true)}>New draft</Button> : undefined}
      />

      {!canDraft ? (
        <Alert tone="info" title="Email drafting is not available for your role">
          Ask the founder or an executive assistant to draft emails for you.
        </Alert>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)]">
          <Card bodyClassName="p-0">
            <div className="border-b border-slate-200 p-4 dark:border-slate-800">
              <Select label="Status" name="status" value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">All drafts</option>
                <option value="draft">Drafts</option>
                <option value="confirmed">Approved, not sent</option>
              </Select>
            </div>
            {error ? (
              <div className="p-4"><ErrorState title="Could not load drafts" message={error} onRetry={refresh} /></div>
            ) : drafts === null ? (
              <div className="p-4"><LoadingState label="Loading drafts…" /></div>
            ) : drafts.length === 0 ? (
              <div className="p-4">
                <EmptyState icon="mail" title="No drafts yet" description="Create a draft from a template to get started." action={<Button size="sm" onClick={() => setCreating(true)}>New draft</Button>} />
              </div>
            ) : (
              <ul aria-label="Email drafts" className="divide-y divide-slate-100 dark:divide-slate-800">
                {drafts.map((d) => (
                  <li key={d.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(d.id)}
                      aria-current={d.id === selectedId ? "true" : undefined}
                      className={`flex w-full flex-col gap-1 px-4 py-3 text-left transition-colors hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none dark:hover:bg-slate-800/60 ${d.id === selectedId ? "bg-slate-50 dark:bg-slate-800/60" : ""}`}
                    >
                      <span className="flex items-center justify-between gap-2">
                        <span className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">{d.subject || "No subject"}</span>
                        <Badge tone={STATUS_TONE[d.status]}>{d.status === "draft" ? "Draft" : "Approved"}</Badge>
                      </span>
                      <span className="text-xs text-slate-500 dark:text-slate-400">{d.kind_label} · {d.tone} · {d.recipient || "No recipient yet"}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {selected ? (
            <DraftEditor
              key={selected.id}
              draft={selected}
              onChanged={(d) => {
                setDrafts((list) => list?.map((x) => (x.id === d.id ? d : x)) ?? list);
                refresh();
              }}
              onDeleted={() => {
                setSelectedId(null);
                refresh();
                notify({ tone: "success", title: "Draft deleted" });
              }}
              notify={notify}
            />
          ) : (
            <Card>
              <EmptyState icon="mail" title="Select a draft" description="Choose a draft on the left to edit it, or create a new one." />
            </Card>
          )}
        </div>
      )}

      <NewDraftDialog
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(id) => {
          setSelectedId(id);
          refresh();
          notify({ tone: "success", title: "Draft created", message: "Review it, then record approval when it is ready." });
        }}
      />
    </>
  );
}

function DraftEditor({
  draft,
  onChanged,
  onDeleted,
  notify,
}: {
  draft: EmailDraft;
  onChanged: (d: EmailDraft) => void;
  onDeleted: () => void;
  notify: ReturnType<typeof useToast>["notify"];
}) {
  const { hasPermission, user } = useAuth();
  const isConfirmed = draft.status === "confirmed";
  const canConfirm = !isConfirmed && (draft.author?.id === user?.id || hasPermission("approvals:decide"));

  const [subject, setSubject] = useState(draft.subject);
  const [recipient, setRecipient] = useState(draft.recipient);
  const [body, setBody] = useState(draft.body);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [options, setOptions] = useState<string[] | null>(null);
  const [aiNote, setAiNote] = useState<string | null>(null);
  const [suggestion, setSuggestion] = useState<{ label: string; text: string; note: string } | null>(null);
  const [tick, setTick] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const dirty = subject !== draft.subject || recipient !== draft.recipient || body !== draft.body;

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const updated = await emailsApi.update(draft.id, { subject, recipient, body });
      onChanged(updated);
      notify({ tone: "success", title: "Draft saved" });
    } catch (err) {
      setError(describeError(err));
    } finally {
      setSaving(false);
    }
  }

  async function loadOptions() {
    setError(null);
    try {
      setOptions(await emailsApi.subjectOptions(draft.id));
    } catch (err) {
      setError(describeError(err));
    }
  }

  async function runAi(action: string, label: string) {
    setAiNote(null);
    setSuggestion(null);
    try {
      const res = await emailsApi.aiAction(draft.id, action);
      if (res.status === "completed" && res.data) {
        setSuggestion({ label, text: res.data.suggestion, note: res.data.note });
      } else {
        setAiNote(res.reason ?? "The assistant could not make a suggestion.");
      }
    } catch (err) {
      setError(describeError(err));
    }
  }

  async function confirm() {
    setConfirming(false);
    setError(null);
    try {
      const updated = await emailsApi.confirm(draft.id);
      onChanged(updated);
      notify({ tone: "success", title: "Approval recorded", message: "This draft was not sent. Copy it into your mail client to send." });
    } catch (err) {
      setError(describeError(err));
    }
  }

  async function remove() {
    try {
      await emailsApi.remove(draft.id);
      onDeleted();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <Card
      title={isConfirmed ? "Approved draft" : "Edit draft"}
      description={`${draft.kind_label} · ${draft.tone} tone${draft.author ? ` · by ${draft.author.full_name}` : ""}`}
      actions={<Badge tone={STATUS_TONE[draft.status]}>{STATUS_LABEL[draft.status]}</Badge>}
    >
      <div className="flex flex-col gap-4">
        {error && <Alert tone="danger" title="Something went wrong">{error}</Alert>}
        <Alert tone="info" title="Not sent by FounderOS">
          Approval records your decision only. Copy the text into your own mail client to send it.
        </Alert>

        <Input label="Recipient" name="recipient" type="email" value={recipient} onChange={(e) => setRecipient(e.target.value)} disabled={isConfirmed} maxLength={254} />
        <div className="flex flex-col gap-2">
          <div className="flex items-end gap-2">
            <div className="flex-1">
              <Input label="Subject" name="subject" value={subject} onChange={(e) => setSubject(e.target.value)} disabled={isConfirmed} maxLength={200} />
            </div>
            {!isConfirmed && <Button variant="secondary" size="sm" onClick={loadOptions}>Suggest subjects</Button>}
          </div>
          {options && (
            <div className="flex flex-wrap gap-2" aria-label="Subject suggestions">
              {options.map((o) => (
                <button key={o} type="button" onClick={() => setSubject(o)} className="rounded-full border border-slate-300 px-3 py-1 text-xs text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800">
                  {o}
                </button>
              ))}
            </div>
          )}
        </div>
        <Textarea label="Body" name="body" value={body} onChange={(e) => setBody(e.target.value)} rows={12} maxLength={20000} disabled={isConfirmed} />

        {!isConfirmed && (
          <div className="flex flex-wrap items-center gap-2">
            <Button onClick={save} loading={saving} disabled={!dirty}>Save draft</Button>
            <Button variant="ghost" onClick={() => { setSubject(draft.subject); setRecipient(draft.recipient); setBody(draft.body); }} disabled={!dirty}>Discard changes</Button>
          </div>
        )}

        <div>
          <p className="mb-2 text-sm font-medium text-slate-700 dark:text-slate-200">Wording tools</p>
          <div className="flex flex-wrap gap-2">
            {draft.ai_actions.map((a) => (
              <Button key={a.key} variant="secondary" size="sm" onClick={() => runAi(a.key, a.label)}>
                {a.label}
              </Button>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">Suggestions only. Nothing is saved or sent until you save the draft.</p>
          {aiNote && <p role="status" className="mt-2 text-xs text-slate-600 dark:text-slate-300">{aiNote}</p>}
          {suggestion && (
            <div className="mt-3 rounded-lg border border-indigo-200 bg-indigo-50/50 p-3 dark:border-indigo-500/40 dark:bg-indigo-500/10" aria-label="Suggestion">
              <p className="text-xs font-semibold text-slate-700 dark:text-slate-200">{suggestion.label} suggestion</p>
              <p className="mt-2 whitespace-pre-wrap text-sm text-slate-800 dark:text-slate-100">{suggestion.text}</p>
              <p className="mt-2 text-xs text-slate-500">{suggestion.note}</p>
              <div className="mt-3 flex gap-2">
                <Button size="sm" disabled={isConfirmed} onClick={() => { setBody(suggestion.text); setSuggestion(null); }}>Use in draft</Button>
                <Button size="sm" variant="ghost" onClick={() => setSuggestion(null)}>Dismiss</Button>
              </div>
            </div>
          )}
        </div>

        {!isConfirmed && canConfirm && (
          <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-700">
            <label className="flex items-start gap-3 text-sm text-slate-700 dark:text-slate-200">
              <input type="checkbox" className="mt-1" checked={tick} onChange={(e) => setTick(e.target.checked)} />
              <span>I have read this draft, the recipient is correct, and I approve it. I understand FounderOS will not send it.</span>
            </label>
            <div className="mt-3">
              <Button onClick={() => setConfirming(true)} disabled={!tick || dirty || !recipient.trim()}>Record approval</Button>
              {dirty && <p className="mt-2 text-xs text-slate-500">Save your changes before recording approval.</p>}
              {!recipient.trim() && <p className="mt-2 text-xs text-slate-500">Add a recipient before recording approval.</p>}
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-4 dark:border-slate-800">
          <div>
            <p className="text-sm font-medium text-slate-700 dark:text-slate-200">History</p>
            <ul className="mt-1 space-y-1 text-xs text-slate-500 dark:text-slate-400">
              {draft.versions.slice().reverse().map((v) => (
                <li key={v.version_no}>v{v.version_no} · {v.note || "Saved"} · {v.subject}</li>
              ))}
            </ul>
          </div>
          {!isConfirmed && (
            <Button variant="danger" size="sm" onClick={() => setDeleting(true)}>Delete draft</Button>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={confirming}
        title="Record approval?"
        message="This records that you approved the draft. FounderOS will not send the email. The draft becomes read-only."
        confirmLabel="Record approval"
        onConfirm={confirm}
        onCancel={() => setConfirming(false)}
      />
      <ConfirmDialog
        open={deleting}
        title="Delete this draft?"
        message="The draft will be removed from your list."
        confirmLabel="Delete"
        tone="danger"
        onConfirm={remove}
        onCancel={() => setDeleting(false)}
      />
    </Card>
  );
}
