const STEPS = [
  { n: "01", title: "Capture", body: "Schedule meetings, log notes, receive requests and add tasks as they come up." },
  { n: "02", title: "Organise", body: "Owners, priorities, deadlines and stakeholders stay linked to the work they belong to." },
  { n: "03", title: "Decide and act", body: "Review pending approvals, follow up on stakeholder requests and export reports when needed." },
];

const ROLES = [
  {
    role: "Founder",
    body: "Sets priorities, reviews reports, approves sensitive actions and manages team permissions.",
  },
  {
    role: "Executive assistant",
    body: "Maintains meeting records, drafts communications, manages tasks and coordinates stakeholders.",
  },
  {
    role: "Team member",
    body: "Sees assigned tasks, updates progress, responds to requests and opens authorised documents.",
  },
];

export function ProductOverview() {
  return (
    <section id="product" className="scroll-mt-20 py-16 sm:py-24">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="max-w-2xl">
          <p className="text-sm font-semibold text-indigo-600 dark:text-indigo-300">Product overview</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 dark:text-white">
            From the first conversation to the decision
          </h2>
        </div>

        <ol className="mt-10 grid gap-6 md:grid-cols-3">
          {STEPS.map((s) => (
            <li key={s.n} className="relative rounded-xl border border-slate-200 bg-white p-6 shadow-card dark:border-slate-800 dark:bg-navy-900">
              <span className="text-xs font-semibold tracking-widest text-indigo-500">{s.n}</span>
              <h3 className="mt-2 text-lg font-semibold text-slate-900 dark:text-slate-100">{s.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">{s.body}</p>
            </li>
          ))}
        </ol>

        <div className="mt-12">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Built for three roles</h3>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Each person sees what their role allows. The server enforces this, not just the interface.</p>
          <div className="mt-5 grid gap-4 md:grid-cols-3">
            {ROLES.map((r) => (
              <div key={r.role} className="rounded-xl border border-slate-200 p-5 dark:border-slate-800">
                <p className="text-sm font-semibold text-indigo-700 dark:text-indigo-300">{r.role}</p>
                <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">{r.body}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
