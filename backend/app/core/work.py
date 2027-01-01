"""Shared vocabulary for tasks and calendar recurrence."""

TASK_STATUSES = ("not_started", "in_progress", "waiting", "blocked", "completed", "cancelled")
OPEN_STATUSES = ("not_started", "in_progress", "waiting", "blocked")
TASK_PRIORITIES = ("critical", "high", "medium", "low")
PRIORITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
RECURRENCES = ("none", "daily", "weekly", "monthly")
TASK_VIEWS = ("all", "my", "team", "founder", "today", "upcoming", "overdue", "completed")

# --- Stage 4: meetings and stakeholders -------------------------------------
MEETING_STATUSES = ("scheduled", "held", "cancelled")
ACTION_ITEM_STATUSES = ("proposed", "approved", "rejected")
STAKEHOLDER_CATEGORIES = ("investor", "customer", "partner", "supplier", "advisor", "team", "media", "other")
COMMUNICATION_CHANNELS = ("email", "call", "meeting", "message", "other")
REQUEST_DIRECTIONS = ("incoming", "outgoing")
REQUEST_STATUSES = ("open", "awaiting_response", "responded", "closed")
REQUEST_CLOSED = ("responded", "closed")
PROJECT_STATUSES = ("active", "paused", "closed")

# --- Stage 5: email and documents -------------------------------------------
EMAIL_KINDS = (
    "follow_up", "reminder", "invitation", "rescheduling", "escalation",
    "introduction", "thank_you", "decline", "status_update",
)
EMAIL_TONES = ("formal", "friendly", "concise", "warm", "direct", "persuasive")
EMAIL_STATUSES = ("draft", "confirmed")
DOCUMENT_TYPES = (
    "memo", "letter", "proposal", "board_update", "meeting_minutes",
    "policy", "statement_of_work", "report", "one_pager",
)
DOCUMENT_VISIBILITY = ("private", "team")

# --- Stage 6: trackers and research -----------------------------------------
TRACKER_TEMPLATES = (
    "investor_pipeline", "hiring", "budget", "inventory",
    "customer_list", "project_milestones", "expense_log", "content_calendar",
)
COLUMN_TYPES = ("text", "number", "date", "select", "checkbox")
RESEARCH_CATEGORIES = (
    "market", "competitor", "customer", "regulatory", "technology", "funding", "general",
)
RESEARCH_DEPTHS = ("quick", "standard", "deep")
RESEARCH_FORMATS = ("brief", "report", "table")
SOURCE_VERIFICATION = ("unverified", "link_opened", "checked", "not_found")
RESEARCH_RUN_STATUSES = ("unavailable", "completed", "failed")

# --- Stage 7: presentations and reports -------------------------------------
SLIDE_KINDS = ("title", "agenda", "content", "findings", "recommendations", "conclusion", "table", "chart")
DECK_THEMES = ("ink", "harbour", "mono")
REPORT_TYPES_STAGE7 = (
    "task_overview", "overdue_tasks", "meetings_actions", "stakeholder_requests",
    "calendar_load", "communications_activity", "research_sources",
)
