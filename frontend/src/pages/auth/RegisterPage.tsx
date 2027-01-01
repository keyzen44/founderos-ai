import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { authApi } from "../../api/auth";
import { AuthCard } from "../../components/auth/AuthCard";
import { GuestOnly } from "../../components/auth/RouteGuards";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Field";
import { useAuth } from "../../lib/AuthContext";
import { fieldErrorsFrom, type FieldErrors } from "../../lib/formErrors";
import {
  PASSWORD_MIN_LENGTH,
  validateConfirmPassword,
  validateEmail,
  validatePassword,
  validateRequired,
} from "../../lib/validation";

export default function RegisterPage() {
  return (
    <GuestOnly>
      <RegisterForm />
    </GuestOnly>
  );
}

function RegisterForm() {
  const navigate = useNavigate();
  const { refresh } = useAuth();
  const [form, setForm] = useState({ fullName: "", email: "", password: "", confirm: "" });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);

  const update = (field: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((prev) => ({ ...prev, [field]: e.target.value }));

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const next: FieldErrors = {
      fullName: validateRequired(form.fullName, "Full name") ?? "",
      email: validateEmail(form.email) ?? "",
      password: validatePassword(form.password) ?? "",
      confirm: validateConfirmPassword(form.password, form.confirm) ?? "",
    };
    setErrors(next);
    if (Object.values(next).some(Boolean)) return;

    setBusy(true);
    try {
      await authApi.register({ email: form.email.trim(), full_name: form.fullName.trim(), password: form.password });
      await refresh();
      navigate("/app/dashboard", { replace: true });
    } catch (err) {
      setErrors(fieldErrorsFrom(err, { full_name: "fullName", email: "email", password: "password" }));
      setForm((prev) => ({ ...prev, password: "", confirm: "" }));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard
      title="Create your account"
      subtitle="Set up your FounderOS AI workspace."
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-300">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
        <Input label="Full name" name="fullName" autoComplete="name" value={form.fullName} onChange={update("fullName")} error={errors.fullName || undefined} />
        <Input label="Work email" name="email" type="email" autoComplete="email" value={form.email} onChange={update("email")} error={errors.email || undefined} />
        <Input
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          value={form.password}
          onChange={update("password")}
          error={errors.password || undefined}
          hint={`At least ${PASSWORD_MIN_LENGTH} characters.`}
        />
        <Input label="Confirm password" name="confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={update("confirm")} error={errors.confirm || undefined} />

        <Alert tone="info">The first account created becomes the Founder. Later sign-ups join as team members.</Alert>

        {errors.form && (
          <Alert tone="danger" title="Could not create account">
            {errors.form}
          </Alert>
        )}

        <Button type="submit" size="lg" className="w-full" loading={busy}>
          Create account
        </Button>
      </form>
    </AuthCard>
  );
}
