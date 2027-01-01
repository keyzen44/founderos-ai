import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { authApi } from "../../api/auth";
import { AuthCard } from "../../components/auth/AuthCard";
import { GuestOnly } from "../../components/auth/RouteGuards";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Field";
import { fieldErrorsFrom, type FieldErrors } from "../../lib/formErrors";
import { PASSWORD_MIN_LENGTH, validateConfirmPassword, validatePassword } from "../../lib/validation";

export default function ResetPasswordPage() {
  return (
    <GuestOnly>
      <ResetForm />
    </GuestOnly>
  );
}

function ResetForm() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  if (!token) {
    return (
      <AuthCard title="Reset link missing" subtitle="This page needs a reset link from your email." footer={<Link to="/forgot-password" className="font-medium text-indigo-600 dark:text-indigo-300">Request a new link</Link>}>
        <Alert tone="warning">Open the link from your reset email. Links are valid for 30 minutes and can be used once.</Alert>
      </AuthCard>
    );
  }

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const next: FieldErrors = {
      password: validatePassword(password) ?? "",
      confirm: validateConfirmPassword(password, confirm) ?? "",
    };
    setErrors(next);
    if (next.password || next.confirm) return;
    setBusy(true);
    try {
      await authApi.confirmPasswordReset(token, password);
      setDone(true);
    } catch (err) {
      setErrors(fieldErrorsFrom(err, { password: "password" }));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard
      title="Choose a new password"
      subtitle="Signing in again on every device is required after a reset."
      footer={<Link to="/login" className="font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-300">Back to sign in</Link>}
    >
      {done ? (
        <Alert tone="success" title="Password updated" action={<Link className="font-medium underline" to="/login">Sign in</Link>}>
          Your password has been changed and all other sessions were signed out.
        </Alert>
      ) : (
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
          <Input label="New password" name="password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password || undefined} hint={`At least ${PASSWORD_MIN_LENGTH} characters.`} />
          <Input label="Confirm new password" name="confirm" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} error={errors.confirm || undefined} />
          {errors.form && <Alert tone="danger" title="Could not reset password">{errors.form}</Alert>}
          <Button type="submit" size="lg" className="w-full" loading={busy}>
            Update password
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
