import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { AuthCard } from "../../components/auth/AuthCard";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Field";
import { validateEmail } from "../../lib/validation";

interface LoginErrors {
  email?: string | null;
  password?: string | null;
}

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<LoginErrors>({});
  const [submitted, setSubmitted] = useState(false);

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const next: LoginErrors = {
      email: validateEmail(email),
      // Sign-in accepts any existing password; policy is enforced at registration.
      password: password ? null : "Password is required.",
    };
    setErrors(next);
    if (next.email || next.password) return;
    // No authentication endpoint exists until Stage 2. Do not pretend to sign in.
    setSubmitted(true);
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
        <Input
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={errors.email}
          placeholder="you@company.com"
        />
        <Input
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={errors.password}
        />
        <div className="flex items-center justify-end">
          <span className="text-xs text-slate-500 dark:text-slate-400" title="Password reset is delivered in Stage 2">
            Password reset: Stage 2
          </span>
        </div>

        {submitted && (
          <Alert tone="warning" title="Sign-in is not connected yet">
            Your details are valid, but authentication is delivered in Stage 2 of the roadmap. No session has been created.
          </Alert>
        )}

        <Button type="submit" size="lg" className="w-full">
          Sign in
        </Button>
      </form>
    </AuthCard>
  );
}
