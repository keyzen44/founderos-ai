import { Link } from "react-router-dom";

import { buttonClasses } from "../ui/Button";
import { Icon } from "../ui/Icon";
import { Popover } from "../ui/Popover";

/**
 * Notification bell. No unread count is shown because notifications are not
 * persisted until Stage 9; showing a number now would be invented data.
 */
export function NotificationBell() {
  return (
    <Popover
      label="Notifications"
      align="right"
      panelClassName="w-80"
      triggerClassName="relative flex h-9 w-9 items-center justify-center rounded-lg text-slate-600 transition-colors hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-slate-300 dark:hover:bg-slate-800"
      trigger={<Icon name="bell" className="h-5 w-5" />}
    >
      {(close) => (
        <div className="p-3">
          <p className="px-1 text-sm font-semibold text-slate-900 dark:text-slate-100">Notifications</p>
          <div className="mt-3 flex flex-col items-center rounded-lg border border-dashed border-slate-300 px-4 py-8 text-center dark:border-slate-700">
            <Icon name="bell" className="h-6 w-6 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-slate-700 dark:text-slate-200">No notifications yet</p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Reminders and alerts appear here once notifications are built (Stage 9).
            </p>
          </div>
          <Link
            to="/app/notifications"
            onClick={close}
            className={buttonClasses({ variant: "secondary", size: "sm", className: "mt-3 w-full" })}
          >
            Open notifications
          </Link>
        </div>
      )}
    </Popover>
  );
}
