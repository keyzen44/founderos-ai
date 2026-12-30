import { api } from "./client";

export type RoleName = "FOUNDER" | "EXECUTIVE_ASSISTANT" | "TEAM_MEMBER";

export const ROLE_LABELS: Record<RoleName, string> = {
  FOUNDER: "Founder",
  EXECUTIVE_ASSISTANT: "Executive assistant",
  TEAM_MEMBER: "Team member",
};

export interface CurrentUser {
  id: number;
  email: string;
  full_name: string;
  role: RoleName;
  is_active: boolean;
  created_at: string | null;
  last_login_at: string | null;
}

export interface MeResponse {
  user: CurrentUser;
  permissions: string[];
}

export interface PasswordResetRequestResult {
  message: string;
  delivery: "email" | "not_configured";
  /** Present only when the server runs with AUTH_EXPOSE_RESET_TOKEN (development). */
  reset_token?: string;
}

export interface UserSettingsData {
  timezone: string;
}

export const authApi = {
  me: () => api.get<{ data: MeResponse }>("/auth/me").then((r) => r.data),

  login: (email: string, password: string) =>
    api.post<{ data: { user: CurrentUser } }>("/auth/login", { email, password }).then((r) => r.data.user),

  register: (input: { email: string; full_name: string; password: string }) =>
    api.post<{ data: { user: CurrentUser } }>("/auth/register", input).then((r) => r.data.user),

  logout: () => api.post<{ data: { status: string } }>("/auth/logout"),

  requestPasswordReset: (email: string) =>
    api.post<{ data: PasswordResetRequestResult }>("/auth/password-reset-request", { email }).then((r) => r.data),

  confirmPasswordReset: (token: string, password: string) =>
    api.post<{ data: { status: string } }>("/auth/password-reset", { token, password }),

  updateProfile: (fullName: string) =>
    api.patch<{ data: { user: CurrentUser } }>("/users/me", { full_name: fullName }).then((r) => r.data.user),

  changePassword: (currentPassword: string, newPassword: string) =>
    api.put<{ data: { status: string } }>("/users/me/password", {
      current_password: currentPassword,
      new_password: newPassword,
    }),

  getSettings: () => api.get<{ data: UserSettingsData }>("/users/me/settings").then((r) => r.data),

  updateSettings: (timezone: string) =>
    api.put<{ data: UserSettingsData }>("/users/me/settings", { timezone }).then((r) => r.data),

  listUsers: () => api.get<{ data: { items: CurrentUser[] } }>("/users").then((r) => r.data.items),

  changeRole: (userId: number, role: RoleName) =>
    api.patch<{ data: { user: CurrentUser } }>(`/users/${userId}/role`, { role }).then((r) => r.data.user),
};
