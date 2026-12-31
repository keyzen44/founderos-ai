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
