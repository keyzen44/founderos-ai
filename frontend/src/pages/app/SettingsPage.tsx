import { useState } from "react";

import { AccountSettings } from "../../components/settings/AccountSettings";
import { AIStatusCard } from "../../components/settings/AIStatusCard";
import { TeamSettings } from "../../components/settings/TeamSettings";
import { useAuth } from "../../lib/AuthContext";

import { PageHeader } from "../../components/shared/PageHeader";
import { ThemeSegmented } from "../../components/layout/ThemeSwitcher";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { useToast } from "../../components/ui/Toast";
import { SIDEBAR_STORAGE_KEY } from "../../layouts/AppLayout";
import { THEME_STORAGE_KEY, type ThemePreference } from "../../lib/theme";
import { useTheme } from "../../lib/ThemeContext";

const LABELS: Record<ThemePreference, string> = { light: "Light", dark: "Dark", system: "System" };

export default function SettingsPage() {
  const { preference, setPreference } = useTheme();
  const { notify } = useToast();
  const { hasPermission } = useAuth();
  const [confirmOpen, setConfirmOpen] = useState(false);

  const resetAppearance = () => {
    try {
      window.localStorage.removeItem(THEME_STORAGE_KEY);
      window.localStorage.removeItem(SIDEBAR_STORAGE_KEY);
    } catch {
      // Storage unavailable; the in-memory reset below still applies.
    }
    setPreference("system");
    setConfirmOpen(false);
    notify({ tone: "success", title: "Appearance reset", message: "Theme set to System and sidebar expanded." });
  };

  return (
    <>
      <PageHeader eyebrow="Workspace" title="Settings" description="Your account, team and appearance preferences." />

      <div className="flex flex-col gap-5">
        <Card title="Appearance" description="Choose how FounderOS AI looks on this device. The choice is saved in this browser.">
          <ThemeSegmented onChange={(value) => notify({ title: "Theme updated", message: `${LABELS[value]} theme applied.` })} />
        </Card>

        <AccountSettings />

        {hasPermission("users:read") && <TeamSettings />}

        <AIStatusCard />

        <Card title="Notifications" description="Email and in-app alert preferences.">
          <Alert tone="info" title="Coming in Stage 9">
            Notification preferences are stored per user once the notification engine exists.
          </Alert>
        </Card>

        <Card title="Reset appearance" description={`Current theme: ${LABELS[preference]}. Restores the default theme and sidebar layout in this browser.`}>
          <Button variant="secondary" onClick={() => setConfirmOpen(true)}>
            Reset appearance
          </Button>
        </Card>
      </div>

      <ConfirmDialog
        open={confirmOpen}
        title="Reset appearance?"
        message="This sets the theme back to System and expands the sidebar. Your account data is not affected."
        confirmLabel="Reset"
        tone="danger"
        onConfirm={resetAppearance}
        onCancel={() => setConfirmOpen(false)}
      />
    </>
  );
}
