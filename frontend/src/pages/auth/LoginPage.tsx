import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { authApi } from "../../api/auth";
import { AuthCard } from "../../components/auth/AuthCard";
import { GuestOnly } from "../../components/auth/RouteGuards";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Field";
import { useAuth } from "../../lib/AuthContext";
import { fieldErrorsFrom, type FieldErrors } from "../../lib/formErrors";
import { safeNextPath } from "../../lib/redirect";
import { validateEmail } from "../../lib/validation";

export default function LoginPage() {
  return (
    <GuestOnly>
      <LoginForm />
    </GuestOnly>
  );
}

function LoginForm() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { refresh } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);
  const sessionEnded = params.get("reason") === "expired";

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const next: FieldErrors = {
      email: validateEmail(email) ?? "",
      password: password ? "" : "Password is required.",
    };
    setErrors(next);
    if (next.email || next.password) return;

    setBusy(true);
    try {
      await authApi.login(email.trim(), password);
      await refresh();
      navigate(safeNextPath(params.get("next")), { replace: true });
    } catch (err) {
      setErrors(fieldErrorsFrom(err, { email: "email", password: "password" }));
      setPassword("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard
      title="Welcome back"
      subtitle="Sign in to your FounderOS AI workspace."
      footer={
        <>
          New to FounderOS AI?{" "}
          <Link to="/register" className="font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-300">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
        {sessionEnded && (
          <Alert tone="info" title="You were signed out">
            Your session expired. Sign in again to continue.
          </Alert>
        )}
        <Input
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={errors.email || undefined}
          placeholder="you@company.com"
        />
        <Input
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={errors.password || undefined}
        />
        <div className="flex items-center justify-end">
          <Link to="/forgot-password" className="text-xs font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-300">
            Forgot password?
          </Link>
        </div>

        {errors.form && (
          <Alert tone="danger" title="Sign-in failed">
            {errors.form}
          </Alert>
        )}

        <Button type="submit" size="lg" className="w-full" loading={busy}>
          Sign in
        </Button>
      </form>
    </AuthCard>
  );
}
