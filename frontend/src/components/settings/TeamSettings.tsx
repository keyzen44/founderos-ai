import { useEffect, useState } from "react";

import { authApi, ROLE_LABELS, type CurrentUser, type RoleName } from "../../api/auth";
import { describeError } from "../../lib/formErrors";
import { useAuth } from "../../lib/AuthContext";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { LoadingState } from "../ui/Spinner";
import { useToast } from "../ui/Toast";
import { Alert } from "../ui/Alert";

const ROLE_OPTIONS = Object.keys(ROLE_LABELS) as RoleName[];

/** Team list and role management. Shown only to users with `users:read`. */
export function TeamSettings() {
  const { user, hasPermission } = useAuth();
  const { notify } = useToast();
  const canManage = hasPermission("roles:manage");
  const [users, setUsers] = useState<CurrentUser[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<number, RoleName>>({});
  const [pending, setPending] = useState<{ target: CurrentUser; role: RoleName } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => {
    setError(null);
    authApi
      .listUsers()
      .then(setUsers)
      .catch((err) => setError(describeError(err)));
  };

  useEffect(load, []);

  const confirmChange = async () => {
    if (!pending) return;
    setBusy(true);
    try {
      const updated = await authApi.changeRole(pending.target.id, pending.role);
      setUsers((prev) => prev?.map((u) => (u.id === updated.id ? updated : u)) ?? prev);
      setDrafts((prev) => {
        const next = { ...prev };
        delete next[updated.id];
        return next;
      });
      notify({ tone: "success", title: "Role updated", message: `${updated.full_name} is now ${ROLE_LABELS[updated.role]}.` });
    } catch (err) {
      notify({ tone: "danger", title: "Role not changed", message: describeError(err) });
    } finally {
      setBusy(false);
      setPending(null);
    }
  };

  return (
    <Card title="Team" description={canManage ? "Change what each team member can do." : "Members of this workspace."}>
      {error ? (
        <Alert tone="danger" title="Could not load team" action={<Button variant="secondary" size="sm" onClick={load}>Try again</Button>}>
          {error}
        </Alert>
      ) : users === null ? (
        <LoadingState label="Loading team…" />
      ) : (
        <ul className="divide-y divide-slate-100 dark:divide-slate-800">
          {users.map((member) => {
            const isSelf = member.id === user?.id;
            const draft = drafts[member.id] ?? member.role;
            return (
              <li key={member.id} className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                    {member.full_name}
                    {isSelf && <span className="ml-2 text-xs text-slate-500">(you)</span>}
                  </p>
                  <p className="truncate text-xs text-slate-500 dark:text-slate-400">{member.email}</p>
                </div>
                {canManage && !isSelf ? (
                  <div className="flex items-center gap-2">
                    <label className="sr-only" htmlFor={`role-${member.id}`}>Role for {member.full_name}</label>
                    <select
                      id={`role-${member.id}`}
                      value={draft}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [member.id]: e.target.value as RoleName }))}
                      className="h-9 rounded-lg border border-slate-300 bg-white px-2 text-sm dark:border-slate-700 dark:bg-navy-900"
                    >
                      {ROLE_OPTIONS.map((role) => (
                        <option key={role} value={role}>
                          {ROLE_LABELS[role]}
                        </option>
                      ))}
                    </select>
                    <Button size="sm" variant="secondary" disabled={draft === member.role} onClick={() => setPending({ target: member, role: draft })}>
                      Apply
                    </Button>
                  </div>
                ) : (
                  <Badge>{ROLE_LABELS[member.role]}</Badge>
                )}
              </li>
            );
          })}
        </ul>
      )}

      <ConfirmDialog
        open={pending !== null}
        title="Change role?"
        message={pending ? `Set ${pending.target.full_name} to ${ROLE_LABELS[pending.role]}? Their access changes immediately.` : ""}
        confirmLabel="Change role"
        tone="danger"
        onConfirm={() => void confirmChange()}
        loading={busy}
        onCancel={() => setPending(null)}
      />
    </Card>
  );
}
