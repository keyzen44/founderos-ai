import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { useAuth } from "../../lib/AuthContext";
import { safeNextPath } from "../../lib/redirect";
import { ErrorState } from "../ui/States";
import { LoadingState } from "../ui/Spinner";

/** Protects /app. Anonymous visitors go to /login and return here after sign-in. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { state, refresh } = useAuth();
  const location = useLocation();

  if (state.status === "loading") return <LoadingState label="Checking your session…" />;
  if (state.status === "error") {
    return <ErrorState title="Could not verify your session" message={state.message} onRetry={() => void refresh()} />;
  }
  if (state.status === "anonymous") {
    const next = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  return <>{children}</>;
}

/** Sign-in and register pages send signed-in users straight to the app. */
export function GuestOnly({ children }: { children: ReactNode }) {
  const { state } = useAuth();
  const location = useLocation();
  if (state.status === "authenticated") {
    const next = new URLSearchParams(location.search).get("next");
    return <Navigate to={safeNextPath(next)} replace />;
  }
  return <>{children}</>;
}
