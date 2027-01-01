"""Role and permission catalogue.

This module is the single source of truth for what each role may do. The
database mirrors it (see services/rbac/seed.py), and every protected endpoint
checks a permission code rather than a role name.
"""

ROLE_FOUNDER = "FOUNDER"
ROLE_EXECUTIVE_ASSISTANT = "EXECUTIVE_ASSISTANT"
ROLE_TEAM_MEMBER = "TEAM_MEMBER"

ROLES: dict[str, str] = {
    ROLE_FOUNDER: "Full organisational access. Sets priorities, reviews reports, approves sensitive actions and manages team permissions.",
    ROLE_EXECUTIVE_ASSISTANT: "Manages authorised meetings, meeting records, communications, tasks, stakeholders and reports.",
    ROLE_TEAM_MEMBER: "Works on assigned tasks, updates progress, responds to requests and reads authorised documents.",
}

PERMISSIONS: dict[str, str] = {
    "users:read": "List team members",
    "roles:manage": "Change a member's role",
    "calendar:read": "View calendar",
    "calendar:manage": "Create, edit, reschedule and delete meetings on the calendar",
    "meetings:read": "View meeting records",
    "meetings:manage": "Maintain meeting records and notes",
    "tasks:read_all": "View all tasks in the organisation",
    "tasks:read_assigned": "View tasks assigned to you",
    "tasks:manage": "Create, edit, assign and delete tasks",
    "tasks:update_progress": "Update status and progress of tasks you can see",
    "stakeholders:read": "View stakeholder records",
    "stakeholders:manage": "Create and edit stakeholders and their requests",
    "stakeholder_requests:respond": "Respond to stakeholder requests assigned to you",
    "communications:draft": "Draft emails and communications",
    "documents:read": "Open authorised documents",
    "documents:manage": "Create and edit documents",
    "spreadsheets:manage": "Import and maintain spreadsheets and trackers",
    "research:manage": "Run research and save reports",
    "presentations:manage": "Create presentations",
    "reports:read": "View reports",
    "search:read": "Search authorised records",
    "notifications:read": "View your notifications",
    "ai:use": "Use the AI assistant on authorised data",
    "ai:manage": "Change AI model settings",
    "approvals:submit": "Submit items for approval",
    "approvals:decide": "Approve or reject submitted items",
    "automations:read": "View automations and their run history",
    "automations:manage": "Enable, disable and configure automations",
}

_EA_PERMISSIONS = {
    "calendar:read", "calendar:manage",
    "meetings:read", "meetings:manage",
    "tasks:read_all", "tasks:manage", "tasks:update_progress",
    "stakeholders:read", "stakeholders:manage",
    "communications:draft",
    "documents:read", "documents:manage",
    "spreadsheets:manage", "research:manage", "presentations:manage",
    "reports:read", "search:read", "notifications:read",
    "approvals:submit", "ai:use",
}

_TEAM_PERMISSIONS = {
    "calendar:read",
    "meetings:read",
    "tasks:read_assigned", "tasks:update_progress",
    "stakeholder_requests:respond",
    "documents:read",
    "search:read", "notifications:read",
}

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    ROLE_FOUNDER: frozenset(PERMISSIONS),
    ROLE_EXECUTIVE_ASSISTANT: frozenset(_EA_PERMISSIONS),
    ROLE_TEAM_MEMBER: frozenset(_TEAM_PERMISSIONS),
}
