import type { ComponentType } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { RequireAuth } from "./components/auth/RouteGuards";
import { ModulePlaceholder } from "./components/shared/ModulePlaceholder";
import AppLayout from "./layouts/AppLayout";
import PublicLayout from "./layouts/PublicLayout";
import ResearchPage from "./pages/app/ResearchPage";
import ForgotPasswordPage from "./pages/auth/ForgotPasswordPage";
import LoginPage from "./pages/auth/LoginPage";
import RegisterPage from "./pages/auth/RegisterPage";
import ResetPasswordPage from "./pages/auth/ResetPasswordPage";
import CalendarPage from "./pages/app/CalendarPage";
import DashboardPage from "./pages/app/DashboardPage";
import DocumentsPage from "./pages/app/DocumentsPage";
import ExcelPage from "./pages/app/ExcelPage";
import AIPage from "./pages/app/AIPage";
import EmailPage from "./pages/app/EmailPage";
import MeetingsPage from "./pages/app/MeetingsPage";
import PresentationsPage from "./pages/app/PresentationsPage";
import ApprovalsPage from "./pages/app/ApprovalsPage";
import AutomationsPage from "./pages/app/AutomationsPage";
import ReportsPage from "./pages/app/ReportsPage";
import SettingsPage from "./pages/app/SettingsPage";
import StakeholdersPage from "./pages/app/StakeholdersPage";
import TasksPage from "./pages/app/TasksPage";
import LandingPage from "./pages/landing/LandingPage";
import NotFoundPage from "./pages/NotFoundPage";
import { NAV_ITEMS, getNavItem, type NavKey } from "./lib/navigation";

/** Modules with working pages. All others render the honest placeholder. */
const IMPLEMENTED_PAGES: Partial<Record<NavKey, ComponentType>> = {
  dashboard: DashboardPage,
  calendar: CalendarPage,
  meetings: MeetingsPage,
  tasks: TasksPage,
  stakeholders: StakeholdersPage,
  email: EmailPage,
  ai: AIPage,
  documents: DocumentsPage,
  excel: ExcelPage,
  research: ResearchPage,
  presentations: PresentationsPage,
  approvals: ApprovalsPage,
  automations: AutomationsPage,
  reports: ReportsPage,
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
        <Route path="forgot-password" element={<ForgotPasswordPage />} />
        <Route path="reset-password" element={<ResetPasswordPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      <Route
        path="/app"
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route index element={<Navigate to="/app/dashboard" replace />} />
        {NAV_ITEMS.map((item) => (
          <Route key={item.key} path={item.path.replace(/^\/app\//, "")} element={<ModuleRoute navKey={item.key} />} />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
