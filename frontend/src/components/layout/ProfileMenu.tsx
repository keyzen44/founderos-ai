import { Link } from "react-router-dom";

import { Icon } from "../ui/Icon";
import { Popover } from "../ui/Popover";

/**
 * Profile menu. Sign-in is not connected until Stage 2, so this shows a guest
 * identity rather than an invented user.
 */
export function ProfileMenu() {
  return (
    <Popover
      label="Account menu"
      align="right"
      panelClassName="w-64"
      triggerClassName="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-navy-700 to-indigo-600 text-white shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-navy-950"
      trigger={<Icon name="user" className="h-4 w-4" />}
    >
      {(close) => (
        <div role="menu" aria-label="Account" className="flex flex-col">
          <div className="border-b border-slate-100 px-3 py-3 dark:border-slate-800">
            <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">Guest</p>
            <p className="text-xs text-slate-500 dark:text-slate-400">Sign-in is delivered in Stage 2.</p>
          </div>
          <Link role="menuitem" to="/app/settings" onClick={close} className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800">
            <Icon name="settings" className="h-4 w-4 text-slate-500" />
            Settings
          </Link>
          <Link role="menuitem" to="/login" onClick={close} className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800">
            <Icon name="login" className="h-4 w-4 text-slate-500" />
            Sign in page
          </Link>
        </div>
      )}
    </Popover>
  );
}
