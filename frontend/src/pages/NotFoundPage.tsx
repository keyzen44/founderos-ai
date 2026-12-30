import { Link } from "react-router-dom";

import { buttonClasses } from "../components/ui/Button";

export default function NotFoundPage() {
  return (
    <div className="flex min-h-[calc(100vh-8rem)] items-center justify-center px-4 py-16">
      <div className="max-w-md text-center">
        <p className="text-sm font-semibold text-indigo-500">404</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 dark:text-white">Page not found</h1>
        <p className="mt-3 text-sm text-slate-600 dark:text-slate-400">The page you are looking for does not exist or has moved.</p>
        <div className="mt-6 flex justify-center gap-3">
          <Link to="/" className={buttonClasses()}>Home</Link>
          <Link to="/app/dashboard" className={buttonClasses({ variant: "secondary" })}>Dashboard</Link>
        </div>
      </div>
    </div>
  );
}
