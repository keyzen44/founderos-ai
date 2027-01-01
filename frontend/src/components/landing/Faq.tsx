const QUESTIONS = [
  {
    q: "Does FounderOS AI need a paid AI service?",
    a: "No. The default AI provider is Ollama, which runs models locally. Optional external providers can be configured, but none is required.",
  },
  {
    q: "Does the app still work if the AI model is offline?",
    a: "It is designed to. AI is an added layer; the calendar, tasks, stakeholders and approvals do not depend on it.",
  },
  {
    q: "Who can see my data?",
    a: "Access is set by role: Founder, Executive Assistant or Team Member. The server checks permissions on every request, not only in the interface.",
  },
  {
    q: "Will it send emails for me?",
    a: "Never without your explicit confirmation. Drafts are saved for you to review, edit and send yourself.",
  },
  {
    q: "Can I host it myself?",
    a: "Yes. The project is open source under the MIT License and is set up for Docker Compose, with SQLite for development and a PostgreSQL-compatible setup for production.",
  },
  {
    q: "Is it ready for production use?",
    a: "Not yet. Modules are being built in stages and are verified before they are described as complete. The project's FEATURE_STATUS.md lists what works today.",
  },
];

export function Faq() {
  return (
    <section id="faq" className="scroll-mt-20 py-16 sm:py-24">
      <div className="mx-auto max-w-3xl px-4 sm:px-6">
        <p className="text-sm font-semibold text-indigo-600 dark:text-indigo-300">FAQ</p>
        <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 dark:text-white">Common questions</h2>
        <div className="mt-8 divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-navy-900">
          {QUESTIONS.map((item) => (
            <details key={item.q} className="group px-5 py-4">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 rounded-md text-sm font-medium text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-slate-100">
                {item.q}
                <span aria-hidden="true" className="text-slate-400 transition-transform group-open:rotate-45">+</span>
              </summary>
              <p className="mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-400">{item.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  );
}
