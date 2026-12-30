import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { cn } from "../../lib/cn";
import { Icon, type IconName } from "./Icon";
import { Popover } from "./Popover";

export interface DropdownItem {
  id: string;
  label: string;
  description?: string;
  icon?: IconName;
  /** Internal route; renders a link when provided. */
  to?: string;
  onSelect?: () => void;
  checked?: boolean;
  danger?: boolean;
}

interface DropdownProps {
  label: string;
  trigger: ReactNode;
  triggerClassName?: string;
  items: DropdownItem[];
  align?: "left" | "right";
  header?: ReactNode;
}

const ITEM =
  "flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors focus-visible:outline-none focus-visible:bg-slate-100 dark:focus-visible:bg-slate-800";

export function Dropdown({ label, trigger, triggerClassName, items, align = "right", header }: DropdownProps) {
  return (
    <Popover label={label} trigger={trigger} triggerClassName={triggerClassName} align={align}>
      {(close) => (
        <div role="menu" aria-label={label} className="flex flex-col">
          {header && <div className="px-3 py-2">{header}</div>}
          {items.map((item) => {
            const content = (
              <>
                {item.icon && <Icon name={item.icon} className="h-4 w-4 text-slate-500" />}
                <span className="flex-1">
                  <span className="block font-medium">{item.label}</span>
                  {item.description && (
                    <span className="block text-xs text-slate-500 dark:text-slate-400">{item.description}</span>
                  )}
                </span>
                {item.checked && <Icon name="check" className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />}
              </>
            );
            const tone = item.danger
              ? "text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-500/10"
              : "text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800";
            if (item.to) {
              return (
                <Link
                  key={item.id}
                  role="menuitem"
                  to={item.to}
                  onClick={() => {
                    item.onSelect?.();
                    close();
                  }}
                  className={cn(ITEM, tone)}
                >
                  {content}
                </Link>
              );
            }
            return (
              <button
                key={item.id}
                type="button"
                role="menuitemradio"
                aria-checked={item.checked === undefined ? undefined : item.checked}
                onClick={() => {
                  item.onSelect?.();
                  close();
                }}
                className={cn(ITEM, tone)}
              >
                {content}
              </button>
            );
          })}
        </div>
      )}
    </Popover>
  );
}
