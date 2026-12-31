"""Shared vocabulary for tasks and calendar recurrence."""

TASK_STATUSES = ("not_started", "in_progress", "waiting", "blocked", "completed", "cancelled")
OPEN_STATUSES = ("not_started", "in_progress", "waiting", "blocked")
TASK_PRIORITIES = ("critical", "high", "medium", "low")
PRIORITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
RECURRENCES = ("none", "daily", "weekly", "monthly")
TASK_VIEWS = ("all", "my", "team", "founder", "today", "upcoming", "overdue", "completed")
