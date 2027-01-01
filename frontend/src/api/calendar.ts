import { api } from "./client";

export type Recurrence = "none" | "daily" | "weekly" | "monthly";

/** One occurrence of an event. Recurring series are expanded by the server. */
export interface CalendarItem {
  id: number;
  event_id: number;
  title: string;
  description: string;
  timezone: string;
  starts_at: string;
  ends_at: string;
  starts_local: string;
  ends_local: string;
  occurrence_start: string;
  occurrence_end: string;
  occurrence_starts_local: string;
  occurrence_ends_local: string;
  location: string;
  meeting_link: string;
  attendees: string[];
  reminders_minutes: number[];
  recurrence: Recurrence;
  recurrence_until: string | null;
  is_recurring: boolean;
  created_by: number | null;
}

export type EventInput = {
  title: string;
  description: string;
  timezone: string;
  starts_at: string;
  ends_at: string;
  location: string;
  meeting_link: string;
  attendees: string[];
  reminders_minutes: number[];
  recurrence: Recurrence;
  recurrence_until: string | null;
  check_conflicts?: boolean;
  confirm_conflicts?: boolean;
};

export interface ScheduleConflict {
  event_id: number;
  title: string;
  starts_at: string;
  ends_at: string;
}

export interface ChangeHistoryItem {
  id: number;
  action: string;
  actor: { id: number; full_name: string } | null;
  changes: Record<string, { from: unknown; to: unknown }>;
  created_at: string;
}

export interface EventDetail {
  id: number;
  title: string;
  description: string;
  timezone: string;
  starts_at: string;
  ends_at: string;
  starts_local: string;
  ends_local: string;
  location: string;
  meeting_link: string;
  attendees: string[];
  reminders_minutes: number[];
  recurrence: Recurrence;
  recurrence_until: string | null;
  is_recurring: boolean;
  created_by: number | null;
}

export const calendarApi = {
  /** `start` and `end` are wall-clock strings in the user's zone, e.g. "2027-01-04T00:00". */
  list: (start: string, end: string) =>
    api
      .get<{ data: { items: CalendarItem[]; timezone: string } }>(
        `/calendar/events?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`,
      )
      .then((r) => r.data),

  create: (input: EventInput) =>
    api.post<{ data: { event: EventDetail } }>("/calendar/events", input).then((r) => r.data.event),

  update: (id: number, patch: Partial<EventInput>) =>
    api.patch<{ data: { event: EventDetail } }>(`/calendar/events/${id}`, patch).then((r) => r.data.event),

  remove: (id: number) => api.delete<{ data: { status: string } }>(`/calendar/events/${id}`),

  history: (id: number) =>
    api.get<{ data: { items: ChangeHistoryItem[] } }>(`/calendar/events/${id}/history`).then((r) => r.data.items),
};
