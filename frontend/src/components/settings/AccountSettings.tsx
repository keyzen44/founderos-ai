import { useEffect, useState, type FormEvent } from "react";

import { authApi, ROLE_LABELS } from "../../api/auth";
import { describeError, fieldErrorsFrom, type FieldErrors } from "../../lib/formErrors";
import { useAuth } from "../../lib/AuthContext";
import { PASSWORD_MIN_LENGTH, validateConfirmPassword, validatePassword, validateRequired } from "../../lib/validation";
import { Alert } from "../ui/Alert";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { Input, Select } from "../ui/Field";
import { useToast } from "../ui/Toast";
import { LoadingState } from "../ui/Spinner";

/** Common IANA zones. The stored value is validated by the server against the full tz database. */
export const TIMEZONES = [
  "Asia/Kolkata",
  "Europe/Amsterdam",
  "Europe/London",
  "Europe/Berlin",
  "America/New_York",
  "America/Los_Angeles",
  "Asia/Dubai",
  "Asia/Singapore",
  "Australia/Sydney",
  "UTC",
];

export function AccountSettings() {
  return (
    <div className="flex flex-col gap-5">
      <ProfileCard />
      <PreferencesCard />
      <PasswordCard />
    </div>
  );
}

function ProfileCard() {
  const { user, refresh } = useAuth();
  const { notify } = useToast();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const problem = validateRequired(fullName, "Full name");
    setError(problem);
    if (problem) return;
    setBusy(true);
    try {
      await authApi.updateProfile(fullName.trim());
      await refresh();
      notify({ tone: "success", title: "Profile saved" });
    } catch (err) {
      setError(fieldErrorsFrom(err, { full_name: "fullName" }).fullName ?? describeError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Profile" description={`Signed in as ${user?.email ?? ""} · ${user ? ROLE_LABELS[user.role] : ""}`}>
      <form onSubmit={onSubmit} noValidate className="flex max-w-md flex-col gap-4">
        <Input label="Full name" name="fullName" autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} error={error} />
        <div>
          <Button type="submit" loading={busy}>Save profile</Button>
        </div>
      </form>
    </Card>
  );
}

function PreferencesCard() {
  const { notify } = useToast();
  const [timezone, setTimezone] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    authApi
      .getSettings()
      .then((s) => setTimezone(s.timezone))
      .catch((err) => setLoadError(describeError(err)));
  }, []);

  const onSave = async () => {
    if (!timezone) return;
    setBusy(true);
    try {
      const saved = await authApi.updateSettings(timezone);
      setTimezone(saved.timezone);
      notify({ tone: "success", title: "Time zone saved", message: `Calendar times will use ${saved.timezone}.` });
    } catch (err) {
      notify({ tone: "danger", title: "Could not save", message: describeError(err) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Time zone" description="Used for calendar events, reminders and scheduled reports.">
      {loadError ? (
        <Alert tone="danger" title="Could not load preferences">{loadError}</Alert>
      ) : timezone === null ? (
        <LoadingState label="Loading preferences…" />
      ) : (
        <div className="flex max-w-md flex-col gap-4">
          <Select label="Time zone" name="timezone" value={timezone} onChange={(e) => setTimezone(e.target.value)}>
            {TIMEZONES.includes(timezone) ? null : <option value={timezone}>{timezone}</option>}
            {TIMEZONES.map((tz) => (
              <option key={tz} value={tz}>
                {tz}
              </option>
            ))}
          </Select>
          <div>
            <Button onClick={onSave} loading={busy}>Save time zone</Button>
          </div>
        </div>
      )}
    </Card>
  );
}

function PasswordCard() {
  const { notify } = useToast();
  const [form, setForm] = useState({ current: "", next: "", confirm: "" });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);

  const update = (field: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((prev) => ({ ...prev, [field]: e.target.value }));

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const next: FieldErrors = {
      current: form.current ? "" : "Enter your current password.",
      next: validatePassword(form.next) ?? "",
      confirm: validateConfirmPassword(form.next, form.confirm) ?? "",
    };
    if (!next.next && form.next === form.current) next.next = "Choose a password you have not used here before.";
    setErrors(next);
    if (Object.values(next).some(Boolean)) return;

    setBusy(true);
    try {
      await authApi.changePassword(form.current, form.next);
      setForm({ current: "", next: "", confirm: "" });
      setErrors({});
      notify({ tone: "success", title: "Password changed", message: "Other devices were signed out." });
    } catch (err) {
      setErrors(fieldErrorsFrom(err, { current_password: "current", new_password: "next" }));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Password" description="Changing your password signs out your other devices. This session stays signed in.">
      <form onSubmit={onSubmit} noValidate className="flex max-w-md flex-col gap-4">
        <Input label="Current password" name="current" type="password" autoComplete="current-password" value={form.current} onChange={update("current")} error={errors.current || undefined} />
        <Input label="New password" name="new" type="password" autoComplete="new-password" value={form.next} onChange={update("next")} error={errors.next || undefined} hint={`At least ${PASSWORD_MIN_LENGTH} characters.`} />
        <Input label="Confirm new password" name="confirmNew" type="password" autoComplete="new-password" value={form.confirm} onChange={update("confirm")} error={errors.confirm || undefined} />
        {errors.form && <Alert tone="danger">{errors.form}</Alert>}
        <div>
          <Button type="submit" loading={busy}>Change password</Button>
        </div>
      </form>
    </Card>
  );
}
