import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { authApi, type CurrentUser } from "../api/auth";
import { ApiError } from "../api/client";

export type AuthState =
  | { status: "loading" }
  | { status: "anonymous" }
  | { status: "error"; message: string }
  | { status: "authenticated"; user: CurrentUser; permissions: string[] };

interface AuthContextValue {
  state: AuthState;
  user: CurrentUser | null;
  hasPermission: (code: string) => boolean;
  refresh: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  const refresh = useCallback(async () => {
    setState((prev) => (prev.status === "authenticated" ? prev : { status: "loading" }));
    try {
      const me = await authApi.me();
      setState({ status: "authenticated", user: me.user, permissions: me.permissions });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setState({ status: "anonymous" });
      } else {
        const message = err instanceof ApiError ? err.message : "Could not verify your session.";
        setState({ status: "error", message });
      }
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const signOut = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setState({ status: "anonymous" });
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      state,
      user: state.status === "authenticated" ? state.user : null,
      hasPermission: (code: string) => state.status === "authenticated" && state.permissions.includes(code),
      refresh,
      signOut,
    }),
    [state, refresh, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
