import { useEffect, useState, type FormEvent } from "react";

import { ApiError } from "../../api/client";
import { calendarApi, type CalendarItem, type ChangeHistoryItem, type EventInput, type Recurrence, type ScheduleConflict } from "../../api/calendar";
import { describeError } from "../../lib/formErrors";
import { formatInstant, formatYmd, ymdOf } from "../../lib/dates";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { Input, Select, Textarea } from "../ui/Field";
import { Modal } from "../ui/Modal";
import { LoadingState } from "../ui/Spinner";
import { useToast } from "../ui/Toast";
import { TIMEZONES } from "../settings/AccountSettings";

interface Props {
  open: boolean;
  onClose: () => void;
  onChanged: () => void;
  canManage: boolean;
  userTimezone: string;
  /** Edit an existing occurrence (edits and deletes apply to the whole series). */
  item?: CalendarItem | null;
  /** Start of a new event (wall clock "YYYY-MM-DDTHH:MM"). */
  defaultStart?: string;
}

interface FormState {
  title: string;
  description: string;
  timezone: string;
  starts_at: string;
  ends_at: string;
  location: string;
  meeting_link: string;
  attendees: string;
  reminders: string;
  recurrence: Recurrence;
  recurrence_until: string;
}

function addHour(wall: string): string {
  const [date, time] = wall.split("T");
  const [h, m] = (time ?? "09:00").split(":").map(Number) as [number, number];
  const total = h * 60 + m + 60;
  const day = total >= 24 * 60 ? addOneDay(date!) : date!;
  const mins = total % (24 * 60);
  return `${day}T${String(Math.floor(mins / 60)).padStart(2, "0")}:${String(mins % 60).padStart(2, "0")}`;
}

function addOneDay(ymd: string): string {
  const d = new Date(`${ymd}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}

function toForm(item: CalendarItem | null | undefined, defaults: { start: string; tz: string }): FormState {
  if (item) {
    return {
      title: item.title,
      description: item.description,
      timezone: item.timezone,
      starts_at: item.starts_local,
      ends_at: item.ends_local,
      location: item.location,
      meeting_link: item.meeting_link,
      attendees: item.attendees.join(", "),
      reminders: item.reminders_minutes.join(", "),
      recurrence: item.recurrence,
      recurrence_until: item.recurrence_until ?? "",
    };
  }
  return {
    title: "",
    description: "",
    timezone: defaults.tz,
    starts_at: defaults.start,
    ends_at: addHour(defaults.start),
    location: "",
    meeting_link: "",
    attendees: "",
    reminders: "15",
    recurrence: "none",
    recurrence_until: "",
  };
}

function parseList(value: string): string[] {
  return value.split(/[\s,;]+/).map((v) => v.trim()).filter(Boolean);
}

function parseMinutes(value: string): number[] {
  return parseList(value).map(Number).filter((n) => Number.isFinite(n));
}

export function EventDialog({ open, onClose, onChanged, canManage, userTimezone, item, defaultStart }: Props) {
  const { notify } = useToast();
  const isEdit = Boolean(item);
  const [form, setForm] = useState<FormState>(() => toForm(item, { start: defaultStart ?? "", tz: userTimezone }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [titleError, setTitleError] = useState<string | null>(null);
  const [conflicts, setConflicts] = useState<ScheduleConflict[]>([]);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [history, setHistory] = useState<ChangeHistoryItem[] | null>(null);

  useEffect(() => {
    if (open) {
      setForm(toForm(item, { start: defaultStart ?? "", tz: userTimezone }));
      setError(null);
      setConflicts([]);
      setShowHistory(false);
      setHistory(null);
    }
  }, [open, item, defaultStart, userTimezone]);

  const set = (key: keyof FormState) => (e: { target: { value: string } }) =>
    setForm((prev) => ({ ...prev, [key]: e.target.value }));

  const buildInput = (confirm: boolean): EventInput => ({
    title: form.title.trim(),
    description: form.description,
    timezone: form.timezone,
    starts_at: form.starts_at,
    ends_at: form.ends_at,
    location: form.location.trim(),
    meeting_link: form.meeting_link.trim(),
    attendees: parseList(form.attendees),
    reminders_minutes: parseMinutes(form.reminders),
    recurrence: form.recurrence,
    recurrence_until: form.recurrence === "none" || !form.recurrence_until ? null : form.recurrence_until,
    check_conflicts: true,
    confirm_conflicts: confirm,
  });

  const submit = async (confirm: boolean) => {
    setError(null);
    setBusy(true);
    try {
      if (isEdit && item) {
        await calendarApi.update(item.event_id, buildInput(confirm));
        notify({ tone: "success", title: "Event updated" });
      } else {
        await calendarApi.create(buildInput(confirm));
        notify({ tone: "success", title: "Event scheduled" });
      }
      setConflicts([]);
      onChanged();
      onClose();
    } catch (err) {
      if (err instanceof ApiError && err.code === "SCHEDULE_CONFLICT") {
        setConflicts(err.details as unknown as ScheduleConflict[]);
      } else {
        setError(describeError(err));
      }
    } finally {
      setBusy(false);
    }
  };

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!form.title.trim()) {
      setTitleError("Give the event a title.");
      return;
    }
    setTitleError(null);
    if (!form.starts_at || !form.ends_at) {
      setError("Choose a start and an end time.");
      return;
    }
    void submit(false);
  };

  const onDelete = async () => {
    if (!item) return;
    setBusy(true);
    try {
      await calendarApi.remove(item.event_id);
      notify({ tone: "success", title: "Event deleted" });
      setConfirmDelete(false);
      onChanged();
      onClose();
    } catch (err) {
      notify({ tone: "danger", title: "Could not delete", message: describeError(err) });
    } finally {
      setBusy(false);
    }
  };

  const loadHistory = async () => {
    if (!item) return;
    setShowHistory(true);
    if (history === null) {
      try {
        setHistory(await calendarApi.history(item.event_id));
      } catch (err) {
        notify({ tone: "danger", title: "Could not load history", message: describeError(err) });
      }
    }
  };

  const readOnly = !canManage;
  const title = !canManage ? "Event details" : isEdit ? "Edit event" : "New event";

  return (
    <>
      <Modal
        open={open}
        onClose={onClose}
        title={title}
        description={isEdit && item ? `Occurrence on ${formatYmd(ymdOf(item.occurrence_starts_local), { weekday: "short", day: "numeric", month: "short", year: "numeric" })}` : undefined}
        size="lg"
        footer={
          <div className="flex w-full flex-wrap items-center justify-between gap-2">
            <div className="flex gap-2">
              {isEdit && canManage && (
                <Button variant="danger" size="sm" onClick={() => setConfirmDelete(true)} disabled={busy}>
                  Delete
                </Button>
              )}
              {isEdit && (
                <Button variant="ghost" size="sm" onClick={loadHistory}>
                  Change history
                </Button>
              )}
            </div>
            <div className="flex gap-2">
              <Button variant="secondary" onClick={onClose}>
                {readOnly ? "Close" : "Cancel"}
              </Button>
              {!readOnly && (
                <Button type="submit" form="event-form" loading={busy}>
                  {isEdit ? "Save changes" : "Schedule"}
                </Button>
              )}
            </div>
          </div>
        }
      >
        <form id="event-form" onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
          {error && <Alert tone="danger">{error}</Alert>}
          {conflicts.length > 0 && (
            <Alert tone="warning" title="This overlaps existing events">
              <ul className="mt-1 list-disc pl-5">
                {conflicts.map((c) => (
                  <li key={`${c.event_id}-${c.starts_at}`}>
                    {c.title} · {formatInstant(c.starts_at, userTimezone, { weekday: "short", day: "numeric", month: "short" })}, {formatInstant(c.starts_at, userTimezone, { hour: "2-digit", minute: "2-digit" })}–{formatInstant(c.ends_at, userTimezone, { hour: "2-digit", minute: "2-digit" })}
                  </li>
                ))}
              </ul>
              {canManage && (
                <div className="mt-3 flex gap-2">
                  <Button size="sm" variant="secondary" onClick={() => setConflicts([])}>
                    Change time
                  </Button>
                  <Button size="sm" variant="danger" loading={busy} onClick={() => void submit(true)}>
                    Save anyway
                  </Button>
                </div>
              )}
            </Alert>
          )}

          <Input
            label="Title"
            name="title"
            value={form.title}
            onChange={(e) => {
              set("title")(e);
              if (titleError) setTitleError(null);
            }}
            error={titleError}
            disabled={readOnly}
            maxLength={200}
          />

          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="Starts" name="starts_at" type="datetime-local" value={form.starts_at} onChange={set("starts_at")} disabled={readOnly} />
            <Input label="Ends" name="ends_at" type="datetime-local" value={form.ends_at} onChange={set("ends_at")} disabled={readOnly} />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <Select label="Time zone" name="timezone" value={form.timezone} onChange={set("timezone")} disabled={readOnly}>
              {TIMEZONES.includes(form.timezone) ? null : <option value={form.timezone}>{form.timezone}</option>}
              {TIMEZONES.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </Select>
            <Select label="Repeats" name="recurrence" value={form.recurrence} onChange={set("recurrence")} disabled={readOnly}>
              <option value="none">Does not repeat</option>
              <option value="daily">Every day</option>
              <option value="weekly">Every week</option>
              <option value="monthly">Every month</option>
            </Select>
          </div>

          {form.recurrence !== "none" && (
            <Input label="Repeat until" name="recurrence_until" type="date" value={form.recurrence_until} onChange={set("recurrence_until")} disabled={readOnly} hint="Leave blank to repeat without an end date." />
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="Location" name="location" value={form.location} onChange={set("location")} disabled={readOnly} maxLength={200} />
            <Input label="Meeting link" name="meeting_link" type="url" value={form.meeting_link} onChange={set("meeting_link")} disabled={readOnly} placeholder="https://" />
          </div>

          <Input label="Attendees" name="attendees" value={form.attendees} onChange={set("attendees")} disabled={readOnly} hint="Email addresses, separated by commas." />
          <Input label="Reminders (minutes before)" name="reminders" value={form.reminders} onChange={set("reminders")} disabled={readOnly} hint="Saved with the event. Event reminders are not sent yet; deadline reminders come from the Automations page." />
          <Textarea label="Notes" name="description" value={form.description} onChange={set("description")} disabled={readOnly} rows={3} />

          {showHistory && (
            <section aria-label="Change history" className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Change history</h3>
              {history === null ? (
                <LoadingState label="Loading history…" />
              ) : history.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">No changes recorded.</p>
              ) : (
                <ul className="mt-2 flex flex-col gap-2 text-sm">
                  {history.map((h) => (
                    <li key={h.id} className="text-slate-600 dark:text-slate-300">
                      <span className="font-medium">{h.actor?.full_name ?? "Someone"}</span> {h.action}{" "}
                      <span className="text-xs text-slate-500">{new Date(h.created_at).toLocaleString("en-GB")}</span>
                      {Object.keys(h.changes).length > 0 && (
                        <span className="block text-xs text-slate-500">{Object.keys(h.changes).join(", ")}</span>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}
        </form>
      </Modal>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this event?"
        message={item?.is_recurring ? "This removes the whole repeating series." : "The event will be removed from the calendar. Its history is kept."}
        confirmLabel="Delete"
        tone="danger"
        loading={busy}
        onConfirm={() => void onDelete()}
        onCancel={() => setConfirmDelete(false)}
      />
    </>
  );
}
