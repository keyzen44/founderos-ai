import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { authApi, type PasswordResetRequestResult } from "../../api/auth";
import { AuthCard } from "../../components/auth/AuthCard";
import { GuestOnly } from "../../components/auth/RouteGuards";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Field";
import { describeError } from "../../lib/formErrors";
import { validateEmail } from "../../lib/validation";

export default function ForgotPasswordPage() {
  return (
    <GuestOnly>
      <ForgotForm />
    </GuestOnly>
  );
}

function ForgotForm() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PasswordResetRequestResult | null>(null);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const problem = validateEmail(email);
    setError(problem);
    if (problem) return;
    setBusy(true);
    try {
      setResult(await authApi.requestPasswordReset(email.trim()));
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard
      title="Reset your password"
      subtitle="Enter your work email and we will send a reset link if an account exists."
      footer={
        <Link to="/login" className="font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-300">
          Back to sign in
        </Link>
      }
    >
      {result ? (
        <div className="flex flex-col gap-4">
          <Alert tone="success" title="Check your inbox">
            {result.message}
          </Alert>
          {result.delivery === "not_configured" && (
            <Alert tone="info" title="Email delivery is not configured">
              This build cannot send email yet, so no message was sent. Ask an administrator for a reset link.
            </Alert>
          )}
          {result.reset_token && (
            <Alert tone="warning" title="Development only">
              Reset link (shown because development mode exposes tokens):{" "}
              <Link className="break-all font-medium underline" to={`/reset-password?token=${encodeURIComponent(result.reset_token)}`}>
                open reset page
              </Link>
            </Alert>
          )}
        </div>
      ) : (
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
          <Input label="Work email" name="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} error={error || undefined} />
          <Button type="submit" size="lg" className="w-full" loading={busy}>
            Send reset link
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
