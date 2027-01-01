import { Link } from "react-router-dom";

import { Logo } from "./Logo";

export function PublicFooter() {
  return (
    <footer className="border-t border-slate-200 bg-white dark:border-slate-800 dark:bg-navy-950">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:px-6 md:grid-cols-[2fr_1fr_1fr]">
        <div>
          <Logo />
          <p className="mt-3 max-w-sm text-sm text-slate-500 dark:text-slate-400">
            An AI-assisted operations workspace for founders, executive assistants and teams.
          </p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Product</p>
          <ul className="mt-3 flex flex-col gap-2 text-sm">
            <li><Link to="/#features" className="text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white">Features</Link></li>
            <li><Link to="/#pricing" className="text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white">Pricing</Link></li>
            <li><Link to="/#faq" className="text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white">FAQ</Link></li>
          </ul>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Account</p>
          <ul className="mt-3 flex flex-col gap-2 text-sm">
            <li><Link to="/login" className="text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white">Sign in</Link></li>
            <li><Link to="/register" className="text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white">Create account</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-slate-100 px-4 py-4 text-center text-xs text-slate-500 dark:border-slate-800 sm:px-6">
        © 2026 FounderOS AI. Open-source under the MIT License.
      </div>
    </footer>
  );
}
