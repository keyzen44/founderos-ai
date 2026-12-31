import { useState, type FormEvent } from "react";

import { assistApi } from "../../api/ai";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { Textarea, Input } from "../ui/Field";
import { Alert } from "../ui/Alert";
import { useToast } from "../ui/Toast";
import { describeError } from "../../lib/formErrors";

/** Ask the assistant for task or calendar suggestions. They appear under "Suggested actions" to confirm. */
export function AssistRequestsCard({ onQueued, canTasks, canCalendar }: { onQueued: () => void; canTasks: boolean; canCalendar: boolean }) {
  const { notify } = useToast();
  const [goal, setGoal] = useState("");
  const [request, setRequest] = useState("");
  const [busy, setBusy] = useState<"tasks" | "calendar" | null>(null);
  const [message, setMessage] = useState<{ tone: "info" | "warning" | "danger"; text: string } | null>(null);

  const finish = (result: { status: string; proposals?: unknown[]; reason?: string }, what: string) => {
    if (result.status === "completed" && result.proposals?.length) {
      setMessage({ tone: "info", text: `Added ${result.proposals.length} ${what} to Suggested actions. Review and confirm each one there.` });
      notify({ tone: "success", title: "Suggestions ready", message: "Confirm them in Suggested actions." });
      onQueued();
      return true;
    }
    setMessage({ tone: "warning", text: result.reason ?? "The assistant did not return any suggestions. Try again with more detail." });
    return false;
  };

  const submitTasks = async (e: FormEvent) => {
    e.preventDefault();
    if (!goal.trim()) return;
    setBusy("tasks");
    setMessage(null);
    try {
      if (finish(await assistApi.tasks(goal.trim()), "task suggestion(s)")) setGoal("");
    } catch (err) {
      setMessage({ tone: "danger", text: describeError(err) });
    } finally {
      setBusy(null);
    }
  };

  const submitCalendar = async (e: FormEvent) => {
    e.preventDefault();
    if (!request.trim()) return;
    setBusy("calendar");
    setMessage(null);
    try {
      if (finish(await assistApi.calendar(request.trim()), "event suggestion")) setRequest("");
    } catch (err) {
      setMessage({ tone: "danger", text: describeError(err) });
    } finally {
      setBusy(null);
    }
  };

  return (
    <Card title="Ask the assistant" description="Describe what you need. The assistant suggests; nothing is saved until you confirm.">
      {!canTasks && !canCalendar ? <Alert tone="info">Your role cannot add tasks or calendar events, so there is nothing to suggest.</Alert> : null}
      <div className="flex flex-col gap-5">
        {canTasks && (
        <form onSubmit={submitTasks} className="flex flex-col gap-2" aria-label="Suggest tasks">
          <Textarea label="Goal, turned into tasks" name="goal" rows={2} maxLength={1000} value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="For example: prepare the board update for next month" />
          <div>
            <Button type="submit" size="sm" variant="secondary" loading={busy === "tasks"} disabled={!goal.trim()}>Suggest tasks</Button>
          </div>
        </form>
        )}
        {canCalendar && (
        <form onSubmit={submitCalendar} className="flex flex-col gap-2" aria-label="Suggest calendar event">
          <Input label="Request, turned into a calendar event" name="request" maxLength={1000} value={request} onChange={(e) => setRequest(e.target.value)} placeholder="For example: 30 minute call with Priya on 14 January 2027 at 10:00" hint="Include the date and start time. The assistant will ask if they are missing." />
          <div>
            <Button type="submit" size="sm" variant="secondary" loading={busy === "calendar"} disabled={!request.trim()}>Suggest event</Button>
          </div>
        </form>
        )}
        {message && <Alert tone={message.tone}>{message.text}</Alert>}
      </div>
    </Card>
  );
}
