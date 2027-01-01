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
  list: (options: { unreadOnly?: boolean; minPriority?: NotificationPriority } = {}) => {
    const qs = new URLSearchParams();
    if (options.unreadOnly) qs.set("unread", "true");
    if (options.minPriority) qs.set("priority", options.minPriority);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return api.get<{ data: { items: AppNotification[]; unread_count: number } }>(`/notifications${suffix}`).then((r) => r.data);
  },
  unreadCount: () => api.get<{ data: { unread_count: number } }>("/notifications/unread-count").then((r) => r.data.unread_count),
  markRead: (id: number) => api.post<{ data: { notification: AppNotification } }>(`/notifications/${id}/read`).then((r) => r.data.notification),
  markAllRead: () => api.post<{ data: { marked: number } }>("/notifications/read-all").then((r) => r.data.marked),
};

export interface NotificationPreference {
  kind: string;
  label: string;
  enabled: boolean;
}

export const notificationPreferencesApi = {
  list: () => api.get<{ data: { items: NotificationPreference[] } }>("/notifications/preferences").then((r) => r.data.items),
  update: (kinds: Record<string, boolean>) =>
    api.put<{ data: { items: NotificationPreference[] } }>("/notifications/preferences", { kinds }).then((r) => r.data.items),
};
