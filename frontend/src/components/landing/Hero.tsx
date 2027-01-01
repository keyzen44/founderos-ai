import { Link } from "react-router-dom";

import { buttonClasses } from "../ui/Button";
import { Icon } from "../ui/Icon";

/** Decorative product preview. Uses structural placeholders only, no figures. */
function PreviewCard() {
  const rows = ["Today's meetings", "Priority tasks", "Pending approvals", "Stakeholder requests"];
  return (
    <div aria-hidden="true" className="relative rounded-2xl border border-slate-200 bg-white p-4 shadow-lift dark:border-slate-800 dark:bg-navy-900">
      <div className="flex items-center gap-1.5 pb-3">
        <span className="h-2.5 w-2.5 rounded-full bg-slate-300 dark:bg-slate-700" />
        <span className="h-2.5 w-2.5 rounded-full bg-slate-300 dark:bg-slate-700" />
        <span className="h-2.5 w-2.5 rounded-full bg-slate-300 dark:bg-slate-700" />
      </div>
      <div className="grid gap-3">
        {rows.map((row) => (
          <div key={row} className="flex items-center gap-3 rounded-xl border border-slate-100 p-3 dark:border-slate-800">
            <span className="h-8 w-8 shrink-0 rounded-lg bg-indigo-100 dark:bg-indigo-500/20" />
            <div className="flex-1">
              <p className="text-xs font-medium text-slate-700 dark:text-slate-200">{row}</p>
              <div className="mt-2 h-2 w-3/4 rounded-full bg-slate-100 dark:bg-slate-800" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function Hero() {
  return (
    <section className="relative overflow-hidden">
      <div className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(60%_50%_at_50%_0%,rgba(99,102,241,0.14),transparent)] dark:bg-[radial-gradient(60%_50%_at_50%_0%,rgba(99,102,241,0.22),transparent)]" />
      <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-16 sm:px-6 sm:py-24 lg:grid-cols-2 lg:gap-16">
        <div>
          <p className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-300">
            <Icon name="ai" className="h-3.5 w-3.5" />
            AI-powered founder operations
          </p>
          <h1 className="mt-5 text-4xl font-semibold tracking-tight text-slate-900 sm:text-5xl dark:text-white">
            One calm workspace for everything a founder has to run.
          </h1>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-slate-600 sm:text-lg dark:text-slate-300">
            FounderOS AI brings meetings, tasks, stakeholders, documents and approvals together, with an assistant that
            only works with data you are authorised to see.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link to="/register" className={buttonClasses({ size: "lg" })}>
              Create an account
              <Icon name="arrowRight" className="h-4 w-4" />
            </Link>
            <Link to="/login" className={buttonClasses({ variant: "secondary", size: "lg" })}>
              Sign in
            </Link>
          </div>
          <p className="mt-4 text-xs text-slate-500 dark:text-slate-400">
            Built to self-host. Your data stays on infrastructure you control.
          </p>
        </div>
        <PreviewCard />
      </div>
    </section>
  );
}
