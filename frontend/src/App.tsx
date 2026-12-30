import type { ComponentType } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { ModulePlaceholder } from "./components/shared/ModulePlaceholder";
import AppLayout from "./layouts/AppLayout";
import PublicLayout from "./layouts/PublicLayout";
import LoginPage from "./pages/auth/LoginPage";
import RegisterPage from "./pages/auth/RegisterPage";
import DashboardPage from "./pages/app/DashboardPage";
import SettingsPage from "./pages/app/SettingsPage";
import LandingPage from "./pages/landing/LandingPage";
import NotFoundPage from "./pages/NotFoundPage";
import { NAV_ITEMS, getNavItem, type NavKey } from "./lib/navigation";

/** Modules with working pages. All others render the honest placeholder. */
const IMPLEMENTED_PAGES: Partial<Record<NavKey, ComponentType>> = {
  dashboard: DashboardPage,
  settings: SettingsPage,
};

function ModuleRoute({ navKey }: { navKey: NavKey }) {
  const Page = IMPLEMENTED_PAGES[navKey];
  if (Page) return <Page />;
  return <ModulePlaceholder item={getNavItem(navKey)} />;
}

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<LandingPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      <Route path="/app" element={<AppLayout />}>
        <Route index element={<Navigate to="/app/dashboard" replace />} />
        {NAV_ITEMS.map((item) => (
          <Route key={item.key} path={item.path.replace(/^\/app\//, "")} element={<ModuleRoute navKey={item.key} />} />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
