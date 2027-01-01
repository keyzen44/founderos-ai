import { useTheme } from "../../lib/ThemeContext";
import { cn } from "../../lib/cn";
import type { ThemePreference } from "../../lib/theme";
import { Dropdown } from "../ui/Dropdown";
import { Icon, type IconName } from "../ui/Icon";

const OPTIONS: { value: ThemePreference; label: string; icon: IconName; description: string }[] = [
  { value: "light", label: "Light", icon: "sun", description: "Bright surfaces" },
  { value: "dark", label: "Dark", icon: "moon", description: "Deep navy surfaces" },
  { value: "system", label: "System", icon: "monitor", description: "Follow your device" },
];

/** Compact theme menu for the top bar and public header. */
export function ThemeMenu() {
  const { preference, resolved, setPreference } = useTheme();
  const current = OPTIONS.find((o) => o.value === preference) ?? OPTIONS[2];
  return (
    <Dropdown
      label={`Theme: ${current.label}. Change theme`}
      align="right"
      trigger={<Icon name={resolved === "dark" ? "moon" : "sun"} className="h-5 w-5" />}
      triggerClassName="flex h-9 w-9 items-center justify-center rounded-lg text-slate-600 transition-colors hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-slate-300 dark:hover:bg-slate-800"
      items={OPTIONS.map((o) => ({
        id: o.value,
        label: o.label,
        description: o.description,
        icon: o.icon,
        checked: o.value === preference,
        onSelect: () => setPreference(o.value),
      }))}
    />
  );
}

/** Segmented control used on the Settings page. */
export function ThemeSegmented({ onChange }: { onChange?: (value: ThemePreference) => void }) {
  const { preference, setPreference } = useTheme();
  return (
    <div role="radiogroup" aria-label="Theme" className="grid grid-cols-1 gap-2 sm:grid-cols-3">
      {OPTIONS.map((o) => {
        const selected = o.value === preference;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => {
              setPreference(o.value);
              onChange?.(o.value);
            }}
            className={cn(
              "flex items-center gap-3 rounded-xl border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
              selected
                ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-500/10"
                : "border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50",
            )}
          >
            <Icon name={o.icon} className={cn("h-5 w-5", selected ? "text-indigo-600 dark:text-indigo-300" : "text-slate-500")} />
            <span>
              <span className="block text-sm font-medium text-slate-900 dark:text-slate-100">{o.label}</span>
              <span className="block text-xs text-slate-500 dark:text-slate-400">{o.description}</span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
