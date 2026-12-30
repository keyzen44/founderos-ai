import { Outlet } from "react-router-dom";

import { PublicFooter } from "../components/layout/PublicFooter";
import { PublicHeader } from "../components/layout/PublicHeader";

export default function PublicLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-white text-slate-900 dark:bg-navy-950 dark:text-slate-100">
      <PublicHeader />
      <main className="flex-1">
        <Outlet />
      </main>
      <PublicFooter />
    </div>
  );
}
