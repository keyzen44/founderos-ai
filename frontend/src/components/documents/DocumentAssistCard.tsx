import { useState, type FormEvent } from "react";

import { documentsApi, type DocumentAssistAction, type DocumentAssistResult } from "../../api/documents";
import { describeError } from "../../lib/formErrors";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Select, Textarea } from "../ui/Field";

const ACTION_LABELS: Record<DocumentAssistAction, string> = {
  draft: "Draft a section",
  rewrite: "Rewrite for clarity",
  grammar: "Fix grammar and spelling",
  summarize: "Summarise",
};

/**
 * AI help inside the editor. The suggestion is shown first; "Use this text" only fills the editor,
 * and the normal save adds the version. The assistant reads the saved text, so it is disabled
 * while there are unsaved edits.
 */
export function DocumentAssistCard({ docId, dirty, onUse }: { docId: number; dirty: boolean; onUse: (text: string) => void }) {
  const [action, setAction] = useState<DocumentAssistAction>("rewrite");
  const [instruction, setInstruction] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<DocumentAssistResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await documentsApi.assist(docId, action, instruction));
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const suggestion = result?.status === "completed" ? result.data.suggestion : null;

  return (
    <section aria-labelledby={`assist-${docId}`} className="flex flex-col gap-3 rounded-xl border border-indigo-100 bg-indigo-50/40 p-4 dark:border-indigo-500/20 dark:bg-indigo-500/5">
      <div>
        <h3 id={`assist-${docId}`} className="text-sm font-semibold text-slate-900 dark:text-slate-100">Help with this document</h3>
        <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
          {dirty ? "Save the version first. The assistant works on the saved text." : "The assistant suggests. Nothing changes until you use the text and save."}
        </p>
      </div>

      <form onSubmit={run} className="flex flex-col gap-3">
        <Select label="What should the assistant do?" name="assist_action" value={action} onChange={(e) => setAction(e.target.value as DocumentAssistAction)} disabled={dirty || busy}>
          {(Object.keys(ACTION_LABELS) as DocumentAssistAction[]).map((key) => (
            <option key={key} value={key}>{ACTION_LABELS[key]}</option>
          ))}
        </Select>
        {action === "draft" && (
          <Textarea
            label="What should the section say?"
            name="assist_instruction"
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            rows={3}
            maxLength={1000}
            disabled={dirty || busy}
            hint="Use facts you have given here or in the document. The assistant will not add figures."
          />
        )}
        <div>
          <Button type="submit" variant="secondary" loading={busy} disabled={dirty || (action === "draft" && !instruction.trim())}>
            Ask the assistant
          </Button>
        </div>
      </form>

      {error && <Alert tone="danger">{error}</Alert>}
      {result?.status === "unavailable" && <Alert tone="warning" title="The assistant could not help">{result.reason}</Alert>}
      {suggestion && (
        <div aria-label="AI suggestion" className="flex flex-col gap-3 rounded-lg bg-white p-3 text-sm ring-1 ring-slate-200 dark:bg-navy-900 dark:ring-slate-800">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Suggestion, not saved yet</p>
          <p className="max-h-64 overflow-y-auto whitespace-pre-wrap font-mono text-[13px] text-slate-800 dark:text-slate-100">{suggestion}</p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => { onUse(suggestion); setResult(null); }}>Use this text</Button>
            <Button size="sm" variant="ghost" onClick={() => setResult(null)}>Discard</Button>
          </div>
        </div>
      )}
    </section>
  );
}
