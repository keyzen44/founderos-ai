import type { IconName } from "../components/ui/Icon";

/**
 * Single source of truth for sidebar modules, mobile navigation, global search
 * and routing. Every item resolves to a real page: either a working page or a
 * clearly labelled placeholder that names the roadmap stage that will build it.
 */

export type NavKey =
  | "dashboard"
  | "calendar"
  | "meetings"
  | "email"
  | "excel"
  | "research"
  | "documents"
  | "presentations"
  | "stakeholders"
  | "tasks"
  | "ai"
  | "automations"
  | "notifications"
  | "approvals"
  | "reports"
  | "settings";

export interface NavItem {
  key: NavKey;
  label: string;
  path: string;
  icon: IconName;
  /** Roadmap stage (1–10) that delivers the full module. */
  stage: number;
  /** True when the page has working functionality today. */
  implemented: boolean;
  summary: string;
  /** Planned capabilities, shown on placeholder pages. */
  capabilities: string[];
}

export const NAV_ITEMS: readonly NavItem[] = [
  {
    key: "dashboard",
    label: "Dashboard",
    path: "/app/dashboard",
    icon: "dashboard",
    stage: 3,
    implemented: true,
    summary: "Founder overview: meetings, priorities, approvals and attention items.",
    capabilities: [],
  },
  {
    key: "calendar",
    label: "Calendar",
    path: "/app/calendar",
    icon: "calendar",
    stage: 3,
    implemented: false,
    summary: "Daily, weekly and monthly schedule with conflict detection.",
    capabilities: [
      "Daily, weekly and monthly views",
      "Conflict detection, Asia/Kolkata by default",
      "Recurring meetings, reminders and change history",
    ],
  },
  {
    key: "meetings",
    label: "Meetings",
    path: "/app/meetings",
    icon: "meetings",
    stage: 4,
    implemented: false,
    summary: "Agendas, notes, transcripts and approved action items.",
    capabilities: [
      "Agenda generator",
      "Notes and transcript upload",
      "AI summaries with approval before tasks are created",
      "DOCX, PDF and Excel export",
    ],
  },
  {
    key: "email",
    label: "Email Assistant",
    path: "/app/email",
    icon: "mail",
    stage: 5,
    implemented: false,
    summary: "Professional email drafts in six tones, with saved templates.",
    capabilities: [
      "Drafts in six tones",
      "Proofread, rewrite and summarise",
      "Templates and draft history",
      "Nothing is sent without explicit confirmation",
    ],
  },
  {
    key: "excel",
    label: "Excel Manager",
    path: "/app/excel",
    icon: "table",
    stage: 6,
    implemented: false,
    summary: "Import spreadsheets, track progress and export versioned files.",
    capabilities: [
      "Excel and CSV import with preview",
      "Eight tracker templates",
      "Filtering, sorting, validation and overdue highlighting",
      "Charts and Excel export",
    ],
  },
  {
    key: "research",
    label: "Research Assistant",
    path: "/app/research",
    icon: "book",
    stage: 6,
    implemented: false,
    summary: "Source-backed research reports with clear fact/recommendation separation.",
    capabilities: [
      "Company, competitor and market research",
      "Sources with working links only",
      "Facts separated from recommendations",
      "Saved and exportable reports",
    ],
  },
  {
    key: "documents",
    label: "Document Studio",
    path: "/app/documents",
    icon: "document",
    stage: 5,
    implemented: false,
    summary: "Editable business documents with templates, versions and DOCX/PDF export.",
    capabilities: [
      "AI drafting and rewriting",
      "Templates and editable content",
      "Version history",
      "DOCX and PDF download",
    ],
  },
  {
    key: "presentations",
    label: "Presentations",
    path: "/app/presentations",
    icon: "presentation",
    stage: 7,
    implemented: false,
    summary: "Editable PowerPoint decks generated from your topic and key points.",
    capabilities: [
      "Structured slide outline",
      "Editable titles and content",
      "Templates, charts and tables",
      "PPTX export",
    ],
  },
  {
    key: "stakeholders",
    label: "Stakeholders",
    path: "/app/stakeholders",
    icon: "users",
    stage: 4,
    implemented: false,
    summary: "Contacts, requests, owners, deadlines and communication history.",
    capabilities: [
      "Contact records with categories and projects",
      "Request tracking with owners and deadlines",
      "Pending response tracking",
      "Founder-attention view",
    ],
  },
  {
    key: "tasks",
    label: "Task Manager",
    path: "/app/tasks",
    icon: "tasks",
    stage: 3,
    implemented: false,
    summary: "Owners, deadlines, subtasks, comments and My / Team / Overdue views.",
    capabilities: [
      "Owners, priorities and deadlines",
      "Subtasks, comments and attachments",
      "My, Founder, Team, Today, Upcoming and Overdue views",
      "Task history",
    ],
  },
  {
    key: "ai",
    label: "AI Assistant",
    path: "/app/ai",
    icon: "ai",
    stage: 8,
    implemented: false,
    summary: "Ask questions about your authorised data; actions need your confirmation.",
    capabilities: [
      "Answers grounded in authorised records",
      "Local Ollama models by default",
      "Confirmation before any sensitive change",
      "Works when the AI model is offline",
    ],
  },
  {
    key: "automations",
    label: "Automations",
    path: "/app/automations",
    icon: "zap",
    stage: 9,
    implemented: false,
    summary: "Scheduled briefings, deadline reminders and weekly reports.",
    capabilities: [
      "Daily founder briefing",
      "Deadline and stakeholder follow-up reminders",
      "Weekly founder report",
      "Execution history with retry",
    ],
  },
  {
    key: "notifications",
    label: "Notifications",
    path: "/app/notifications",
    icon: "bell",
    stage: 9,
    implemented: false,
    summary: "In-app alerts for reminders, changes, overdue tasks and approvals.",
    capabilities: [
      "Unread count and mark as read",
      "Priority indicators",
      "Preferences per notification type",
      "Links to the related record",
    ],
  },
  {
    key: "approvals",
    label: "Approvals",
    path: "/app/approvals",
    icon: "approvals",
    stage: 9,
    implemented: false,
    summary: "Review and decide on sensitive changes, communications and AI actions.",
    capabilities: [
      "Submit, approve and reject",
      "Comments and decision history",
      "Requester, approver and timestamps recorded",
      "Only authorised approvers can decide",
    ],
  },
  {
    key: "reports",
    label: "Reports",
    path: "/app/reports",
    icon: "chart",
    stage: 7,
    implemented: false,
    summary: "Activity, task, meeting and deadline reports built from stored data.",
    capabilities: [
      "Daily, weekly and monthly reports",
      "Filters by date, priority, owner, status and department",
      "Charts and status indicators",
      "Excel, PDF and Word export",
    ],
  },
  {
    key: "settings",
    label: "Settings",
    path: "/app/settings",
    icon: "settings",
    stage: 2,
    implemented: true,
    summary: "Appearance and local preferences. Account settings arrive with sign-in.",
    capabilities: [],
  },
];

export function filterNavItems(query: string): NavItem[] {
  const q = query.trim().toLowerCase();
  if (!q) return [...NAV_ITEMS];
  return NAV_ITEMS.filter(
    (item) =>
      item.label.toLowerCase().includes(q) ||
      item.summary.toLowerCase().includes(q) ||
      item.key.includes(q),
  );
}

export function getNavItem(key: NavKey): NavItem {
  const item = NAV_ITEMS.find((candidate) => candidate.key === key);
  if (!item) {
    throw new Error(`Unknown navigation key: ${key}`);
  }
  return item;
}
