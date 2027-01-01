import { api } from "./client";

export type TaskStatus = "not_started" | "in_progress" | "waiting" | "blocked" | "completed" | "cancelled";
export type TaskPriority = "critical" | "high" | "medium" | "low";
export type TaskView = "all" | "my" | "team" | "founder" | "today" | "upcoming" | "overdue" | "completed";

export const STATUS_LABELS: Record<TaskStatus, string> = {
  not_started: "Not started",
  in_progress: "In progress",
  waiting: "Waiting",
  blocked: "Blocked",
  completed: "Completed",
  cancelled: "Cancelled",
};

export const PRIORITY_LABELS: Record<TaskPriority, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};

export interface Subtask {
  id: number;
  title: string;
  is_done: boolean;
}

export interface TaskComment {
  id: number;
  body: string;
  author: { id: number; full_name: string } | null;
  created_at: string;
}

export interface Task {
  id: number;
  title: string;
  description: string;
  status: TaskStatus;
  priority: TaskPriority;
  recurrence: "none" | "daily" | "weekly" | "monthly";
  assignee: { id: number; full_name: string } | null;
  created_by: number | null;
  due_at: string | null;
  due_local: string | null;
  completed_at: string | null;
  is_overdue: boolean;
  subtasks: Subtask[];
  subtask_done: number;
  subtask_total: number;
  updated_at: string | null;
  comments?: TaskComment[];
}

export interface TaskHistoryItem {
  id: number;
  action: string;
  actor: { id: number; full_name: string } | null;
  changes: Record<string, unknown>;
  created_at: string;
}

export type TaskInput = {
  title: string;
  description?: string;
  status?: TaskStatus;
  priority?: TaskPriority;
  assignee_id?: number | null;
  due_at?: string | null;
  recurrence?: Task["recurrence"];
};

export interface Assignable {
  id: number;
  full_name: string;
  role: string;
}

export const tasksApi = {
  list: (params: { view?: TaskView; status?: string; priority?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params.view) qs.set("view", params.view);
    if (params.status) qs.set("status", params.status);
    if (params.priority) qs.set("priority", params.priority);
    if (params.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: { items: Task[]; timezone: string } }>(`/tasks${suffix}`).then((r) => r.data);
  },

  get: (id: number) => api.get<{ data: { task: Task } }>(`/tasks/${id}`).then((r) => r.data.task),

  create: (input: TaskInput) => api.post<{ data: { task: Task } }>("/tasks", input).then((r) => r.data.task),

  update: (id: number, patch: Partial<TaskInput>) =>
    api
      .patch<{ data: { task: Task; next_task_id: number | null } }>(`/tasks/${id}`, patch)
      .then((r) => r.data),

  remove: (id: number) => api.delete<{ data: { status: string } }>(`/tasks/${id}`),

  addSubtask: (taskId: number, title: string) =>
    api.post<{ data: { task: Task } }>(`/tasks/${taskId}/subtasks`, { title }).then((r) => r.data.task),

  setSubtaskDone: (taskId: number, subtaskId: number, isDone: boolean) =>
    api
      .patch<{ data: { task: Task } }>(`/tasks/${taskId}/subtasks/${subtaskId}`, { is_done: isDone })
      .then((r) => r.data.task),

  comment: (taskId: number, body: string) =>
    api.post<{ data: { task: Task } }>(`/tasks/${taskId}/comments`, { body }).then((r) => r.data.task),

  history: (id: number) =>
    api.get<{ data: { items: TaskHistoryItem[] } }>(`/tasks/${id}/history`).then((r) => r.data.items),

  assignable: () => api.get<{ data: { items: Assignable[] } }>("/users/assignable").then((r) => r.data.items),
};
