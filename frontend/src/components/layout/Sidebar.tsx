import { Icon } from "../ui/Icon";
import { Logo } from "./Logo";
import { NavList } from "./NavList";

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

/** Desktop sidebar. Collapses to an icon rail; hidden below the lg breakpoint. */
export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  return (
    <aside
      aria-label="Primary"
      className={`sticky top-0 hidden h-screen shrink-0 flex-col border-r border-slate-200 bg-white transition-[width] duration-200 lg:flex dark:border-slate-800 dark:bg-navy-900 ${collapsed ? "w-[72px]" : "w-64"}`}
    >
      <div className={`flex h-16 items-center border-b border-slate-200 px-4 dark:border-slate-800 ${collapsed ? "justify-center" : "justify-between"}`}>
        <Logo compact={collapsed} />
      </div>
      <nav className="flex-1 overflow-y-auto px-3 py-4" aria-label="Modules">
        <NavList collapsed={collapsed} />
      </nav>
      <div className="border-t border-slate-200 p-3 dark:border-slate-800">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={!collapsed}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="flex w-full items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
        >
          <Icon name={collapsed ? "chevronRight" : "chevronLeft"} className="h-4 w-4" />
          {!collapsed && <span>Collapse</span>}
        </button>
      </div>
    </aside>
  );
}
