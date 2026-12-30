import { Icon } from "../ui/Icon";
import { GlobalSearch } from "./GlobalSearch";
import { NotificationBell } from "./NotificationBell";
import { ProfileMenu } from "./ProfileMenu";
import { ThemeMenu } from "./ThemeSwitcher";

interface TopbarProps {
  onOpenMenu: () => void;
}

export function Topbar({ onOpenMenu }: TopbarProps) {
  return (
    <header className="sticky top-0 z-40 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/85 px-4 backdrop-blur dark:border-slate-800 dark:bg-navy-900/85 sm:px-6">
      <button
        type="button"
        onClick={onOpenMenu}
        aria-label="Open navigation"
        className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 lg:hidden dark:text-slate-300 dark:hover:bg-slate-800"
      >
        <Icon name="menu" className="h-5 w-5" />
      </button>

      <div className="flex min-w-0 flex-1 justify-center sm:justify-start">
        <GlobalSearch />
      </div>

      <div className="flex items-center gap-1 sm:gap-2">
        <ThemeMenu />
        <NotificationBell />
        <ProfileMenu />
      </div>
    </header>
  );
}
