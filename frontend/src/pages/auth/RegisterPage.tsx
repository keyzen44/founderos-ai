import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { AuthCard } from "../../components/auth/AuthCard";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Input, Select } from "../../components/ui/Field";
import {
  PASSWORD_MIN_LENGTH,
  validateConfirmPassword,
  validateEmail,
  validatePassword,
  validateRequired,
} from "../../lib/validation";

const ROLES = [
  { value: "FOUNDER", label: "Founder" },
  { value: "EXECUTIVE_ASSISTANT", label: "Executive assistant" },
  { value: "TEAM_MEMBER", label: "Team member" },
];

interface RegisterErrors {
  fullName?: string | null;
  email?: string | null;
  role?: string | null;
  password?: string | null;
  confirm?: string | null;
}

export default function RegisterPage() {
  const [form, setForm] = useState({ fullName: "", email: "", role: "", password: "", confirm: "" });
  const [errors, setErrors] = useState<RegisterErrors>({});
  const [submitted, setSubmitted] = useState(false);

  const update = (field: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((prev) => ({ ...prev, [field]: e.target.value }));

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const next: RegisterErrors = {
      fullName: validateRequired(form.fullName, "Full name"),
      email: validateEmail(form.email),
      role: form.role ? null : "Choose the role that describes you.",
      password: validatePassword(form.password),
      confirm: validateConfirmPassword(form.password, form.confirm),
    };
    setErrors(next);
    if (Object.values(next).some(Boolean)) return;
    // Registration endpoint arrives in Stage 2. Nothing is saved yet.
    setSubmitted(true);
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
        <Input label="Full name" name="fullName" autoComplete="name" value={form.fullName} onChange={update("fullName")} error={errors.fullName} />
        <Input label="Work email" name="email" type="email" autoComplete="email" value={form.email} onChange={update("email")} error={errors.email} />
        <Select label="Your role" name="role" value={form.role} onChange={update("role")} error={errors.role}>
          <option value="">Select a role</option>
          {ROLES.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </Select>
        <Input
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          value={form.password}
          onChange={update("password")}
          error={errors.password}
          hint={`At least ${PASSWORD_MIN_LENGTH} characters.`}
        />
        <Input label="Confirm password" name="confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={update("confirm")} error={errors.confirm} />

        {submitted && (
          <Alert tone="warning" title="Registration is not connected yet">
            The form is valid, but account creation is delivered in Stage 2. No account has been created.
          </Alert>
        )}

        <Button type="submit" size="lg" className="w-full">
          Create account
        </Button>
      </form>
    </AuthCard>
  );
}
