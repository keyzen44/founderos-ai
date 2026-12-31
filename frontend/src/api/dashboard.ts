import { api } from "./client";
import type { CalendarItem } from "./calendar";
import type { Task } from "./tasks";

export interface DashboardData {
  timezone: string;
  generated_at: string;
  today_meetings: CalendarItem[];
  upcoming: CalendarItem[];
  conflicts_today: { first: string; second: string; starts_at: string }[];
  priority_tasks: Task[];
  overdue_tasks: Task[];
  counts: {
    open_tasks: number;
    overdue_tasks: number;
    due_today: number;
    blocked_tasks: number;
    meetings_today: number;
  };
  pending_approvals: { count: number | null; reason?: string };
  attention: { kind: string; message: string }[];
  activity: {
    kind: "task" | "calendar";
    entity_id: number;
    title: string;
    action: string;
    actor: string | null;
    created_at: string;
  }[];
}

export const dashboardApi = {
  get: () => api.get<{ data: DashboardData }>("/dashboard").then((r) => r.data),
  briefing: () =>
    api.get<{ data: BriefingData }>("/dashboard/briefing").then((r) => r.data),
};

export interface BriefingData {
  status: "completed" | "facts_only";
  facts: string[];
  narrative: string | null;
  reason: string;
}
