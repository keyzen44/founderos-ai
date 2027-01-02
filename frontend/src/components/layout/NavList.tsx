import { NavLink } from "react-router-dom";

import { cn } from "../../lib/cn";
import { NAV_ITEMS, type NavItem } from "../../lib/navigation";
import { Icon } from "../ui/Icon";
import { Tooltip } from "../ui/Tooltip";

/** Sidebar and mobile drawer link list. Shared so both stay in sync. */
export function NavList({ collapsed = false, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  return (
    <ul className="flex flex-col gap-0.5">
      {NAV_ITEMS.map((item) => (
        <li key={item.key}>
          {collapsed ? (
            <Tooltip content={item.label}>
              <NavRow item={item} collapsed onNavigate={onNavigate} />
            </Tooltip>
          ) : (
            <NavRow item={item} onNavigate={onNavigate} />
          )}
        </li>
      ))}
    </ul>
  );
}

function NavRow({ item, collapsed = false, onNavigate }: { item: NavItem; collapsed?: boolean; onNavigate?: () => void }) {
  return (
    <NavLink
      to={item.path}
      onClick={onNavigate}
      aria-label={collapsed ? item.label : undefined}
      className={({ isActive }) =>
        cn(
          "group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
          collapsed && "justify-center px-0",
          isActive
            ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-200"
            : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100",
        )
      }
    >
      <Icon name={item.icon} className="h-5 w-5" />
      {!collapsed && (
        <>
          <span className="flex-1 truncate">{item.label}</span>
          {!item.implemented && (
            <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-600 dark:bg-slate-800 dark:text-slate-400">
              Soon
            </span>
          )}
        </>
      )}
    </NavLink>
  );
}
