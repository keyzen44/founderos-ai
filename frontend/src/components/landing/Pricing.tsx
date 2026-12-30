import { Link } from "react-router-dom";

import { buttonClasses } from "../ui/Button";
import { Icon } from "../ui/Icon";

const INCLUDED = [
  "Full source code under the MIT License",
  "Self-hosting with Docker Compose",
  "SQLite for development, PostgreSQL-compatible for production",
  "Local AI through Ollama; optional external providers",
];

/** Pricing is intentionally not published. No prices are invented. */
export function Pricing() {
  return (
    <section id="pricing" className="scroll-mt-20 border-t border-slate-200 bg-slate-50/60 py-16 sm:py-24 dark:border-slate-800 dark:bg-navy-900/40">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="max-w-2xl">
          <p className="text-sm font-semibold text-indigo-600 dark:text-indigo-300">Plans</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 dark:text-white">Pricing is not published yet</h2>
          <p className="mt-3 text-slate-600 dark:text-slate-300">
            We have not set commercial prices. The core product is designed to run without mandatory paid services.
          </p>
        </div>

        <div className="mt-10 max-w-xl rounded-2xl border border-indigo-200 bg-white p-8 shadow-card dark:border-indigo-500/30 dark:bg-navy-900">
          <p className="text-sm font-semibold text-indigo-700 dark:text-indigo-300">Self-hosted</p>
          <p className="mt-2 text-2xl font-semibold text-slate-900 dark:text-white">Price to be announced</p>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">Run FounderOS AI on your own infrastructure.</p>
          <ul className="mt-6 flex flex-col gap-3">
            {INCLUDED.map((item) => (
              <li key={item} className="flex items-start gap-3 text-sm text-slate-700 dark:text-slate-300">
                <Icon name="check" className="mt-0.5 h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                {item}
              </li>
            ))}
          </ul>
          <Link to="/register" className={buttonClasses({ className: "mt-8 w-full sm:w-auto" })}>
            Create an account
          </Link>
        </div>
      </div>
    </section>
  );
}
