import { api } from "./client";

export type NotificationPriority = "low" | "normal" | "high" | "urgent";

export interface AppNotification {
  id: number;
  kind: string;
  priority: NotificationPriority;
  title: string;
  body: string;
  link: string | null;
  created_at: string | null;
  read: boolean;
}

export const notificationsApi = {
  list: (unreadOnly = false) =>
    api
      .get<{ data: { items: AppNotification[]; unread_count: number } }>(`/notifications${unreadOnly ? "?unread=true" : ""}`)
      .then((r) => r.data),
  unreadCount: () => api.get<{ data: { unread_count: number } }>("/notifications/unread-count").then((r) => r.data.unread_count),
  markRead: (id: number) => api.post<{ data: { notification: AppNotification } }>(`/notifications/${id}/read`).then((r) => r.data.notification),
  markAllRead: () => api.post<{ data: { marked: number } }>("/notifications/read-all").then((r) => r.data.marked),
};
