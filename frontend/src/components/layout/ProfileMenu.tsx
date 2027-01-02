import { useNavigate } from "react-router-dom";

import { ROLE_LABELS } from "../../api/auth";
import { useAuth } from "../../lib/AuthContext";
import { Icon } from "../ui/Icon";
import { Popover } from "../ui/Popover";

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join("");
}

/** Account menu driven by the signed-in user. Renders nothing for guests. */
export function ProfileMenu() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  if (!user) return null;

  const onSignOut = async () => {
    await signOut();
    navigate("/login", { replace: true });
  };

  return (
    <Popover
      label={`${initials(user.full_name) || "?"} account menu`}
      align="right"
      panelClassName="w-64"
      triggerClassName="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-navy-700 to-indigo-600 text-xs font-semibold text-white shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-navy-950"
      trigger={<span aria-hidden="true">{initials(user.full_name) || "?"}</span>}
    >
      {(close) => (
        <div role="menu" aria-label="Account" className="flex flex-col">
          <div className="border-b border-slate-100 px-3 py-3 dark:border-slate-800">
            <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">{user.full_name}</p>
            <p className="truncate text-xs text-slate-500 dark:text-slate-400">{user.email}</p>
            <p className="mt-1 text-xs font-medium text-indigo-600 dark:text-indigo-300">{ROLE_LABELS[user.role]}</p>
          </div>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              close();
              navigate("/app/settings");
            }}
            className="flex items-center gap-3 rounded-lg px-3 py-2 text-left text-sm text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Icon name="settings" className="h-4 w-4 text-slate-500" />
            Settings
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              close();
              void onSignOut();
            }}
            className="flex items-center gap-3 rounded-lg px-3 py-2 text-left text-sm text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Icon name="login" className="h-4 w-4 text-slate-500" />
            Sign out
          </button>
        </div>
      )}
    </Popover>
  );
}
