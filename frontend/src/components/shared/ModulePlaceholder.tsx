import { Link } from "react-router-dom";

import type { NavItem } from "../../lib/navigation";
import { Badge } from "../ui/Badge";
import { buttonClasses } from "../ui/Button";
import { Card } from "../ui/Card";
import { Icon } from "../ui/Icon";
import { PageHeader } from "./PageHeader";

/**
 * Honest page for a module that is not built yet. It names the roadmap stage
 * and lists planned capabilities, without fake data or working-looking controls.
 */
export function ModulePlaceholder({ item }: { item: NavItem }) {
  return (
    <>
      <PageHeader eyebrow={`Planned · Stage ${item.stage}`} title={item.label} description={item.summary} />

      <Card
        className="mb-6"
        bodyClassName="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between"
      >
        <div className="flex items-start gap-4">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-300">
            <Icon name={item.icon} className="h-6 w-6" />
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">This module is not built yet</h2>
              <Badge tone="warning">Not built</Badge>
            </div>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
              It is scheduled for Stage {item.stage}. Nothing on this page is saved or live.
            </p>
          </div>
        </div>
        <Link to="/app/dashboard" className={buttonClasses({ variant: "secondary", className: "shrink-0" })}>
          Back to dashboard
        </Link>
      </Card>

      {item.capabilities.length > 0 && (
        <Card title="Planned capabilities" description="What this module will include when it is delivered.">
          <ul className="grid gap-3 sm:grid-cols-2">
            {item.capabilities.map((cap) => (
              <li key={cap} className="flex items-start gap-3 rounded-lg border border-slate-200 p-3 text-sm text-slate-700 dark:border-slate-800 dark:text-slate-300">
                <Icon name="check" className="mt-0.5 h-4 w-4 text-slate-400" />
                {cap}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
