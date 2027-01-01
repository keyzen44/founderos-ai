import type { IconName } from "../ui/Icon";
import { Icon } from "../ui/Icon";

const FEATURES: { icon: IconName; title: string; body: string }[] = [
  {
    icon: "meetings",
    title: "Meeting workspace",
    body: "Agendas, notes and transcripts in one place. Action items wait for your approval before they become tasks.",
  },
  {
    icon: "calendar",
    title: "Calendar and tasks",
    body: "Daily, weekly and monthly views with conflict detection in Asia/Kolkata time, and task views for every role.",
  },
  {
    icon: "users",
    title: "Stakeholders",
    body: "Track contacts, requests and pending responses, with a dedicated view of what needs your attention.",
  },
  {
    icon: "document",
    title: "Email and documents",
    body: "Draft and proofread emails in six tones. Create DOCX and PDF documents with version history. Nothing is sent without confirmation.",
  },
  {
    icon: "table",
    title: "Spreadsheets and research",
    body: "Import Excel and CSV, track progress, and build research reports that cite only real, working sources.",
  },
  {
    icon: "ai",
    title: "AI assistant",
    body: "A local-first assistant (Ollama) that reads authorised data and asks before any sensitive change. The app keeps working if it is offline.",
  },
];

export function Features() {
  return (
    <section id="features" className="scroll-mt-20 border-t border-slate-200 bg-slate-50/60 py-16 sm:py-24 dark:border-slate-800 dark:bg-navy-900/40">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="max-w-2xl">
          <p className="text-sm font-semibold text-indigo-600 dark:text-indigo-300">Features</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Everything operational, in one place
          </h2>
          <p className="mt-3 text-slate-600 dark:text-slate-300">
            Each area is designed around the work founders and executive teams actually do every day.
          </p>
        </div>
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => (
            <article key={f.title} className="rounded-xl border border-slate-200 bg-white p-6 shadow-card transition-shadow hover:shadow-lift dark:border-slate-800 dark:bg-navy-900">
              <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-300">
                <Icon name={f.icon} />
              </span>
              <h3 className="mt-4 text-base font-semibold text-slate-900 dark:text-slate-100">{f.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">{f.body}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
