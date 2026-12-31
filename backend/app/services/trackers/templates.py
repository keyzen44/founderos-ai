"""Eight tracker templates with standard columns, plus the rules that drive overdue and summaries.

Column keys are fixed so that the overdue rule and summaries work the same way in every template:
``status`` is the progress column, and a date column named in ``DUE_KEYS`` is the due date.
"""

from typing import Any, Optional

from app.core.errors import ValidationError

# key, label, type, options, required
Col = tuple[str, str, str, tuple[str, ...], bool]

DUE_KEYS = ("due_date", "deadline")
DONE_VALUES = ("done", "completed", "closed", "paid", "published", "received", "won")

TEMPLATES: dict[str, dict[str, Any]] = {
    "investor_pipeline": {
        "label": "Investor pipeline",
        "columns": [
            ("investor", "Investor", "text", (), True),
            ("contact", "Contact", "text", (), False),
            ("stage", "Stage", "select", ("Intro", "First meeting", "Diligence", "Term sheet", "Closed", "Passed"), True),
            ("status", "Status", "select", ("not_started", "in_progress", "waiting", "done"), True),
            ("amount", "Cheque size", "number", (), False),
            ("next_step", "Next step", "text", (), False),
            ("due_date", "Next step due", "date", (), False),
            ("notes", "Notes", "text", (), False),
        ],
    },
    "hiring": {
        "label": "Hiring",
        "columns": [
            ("candidate", "Candidate", "text", (), True),
            ("role", "Role", "text", (), True),
            ("stage", "Stage", "select", ("Applied", "Screen", "Interview", "Offer", "Hired", "Rejected"), True),
            ("status", "Status", "select", ("not_started", "in_progress", "waiting", "done"), True),
            ("source", "Source", "text", (), False),
            ("due_date", "Next action due", "date", (), False),
            ("notes", "Notes", "text", (), False),
        ],
    },
    "budget": {
        "label": "Budget",
        "columns": [
            ("category", "Category", "text", (), True),
            ("planned", "Planned", "number", (), True),
            ("actual", "Actual", "number", (), False),
            ("owner", "Owner", "text", (), False),
            ("status", "Status", "select", ("not_started", "in_progress", "done"), False),
            ("notes", "Notes", "text", (), False),
        ],
    },
    "inventory": {
        "label": "Inventory",
        "columns": [
            ("item", "Item", "text", (), True),
            ("sku", "SKU", "text", (), False),
            ("quantity", "Quantity", "number", (), True),
            ("reorder_at", "Reorder at", "number", (), False),
            ("location", "Location", "text", (), False),
            ("status", "Status", "select", ("in_stock", "low", "out", "on_order"), False),
            ("notes", "Notes", "text", (), False),
        ],
    },
    "customer_list": {
        "label": "Customer list",
        "columns": [
            ("customer", "Customer", "text", (), True),
            ("contact", "Contact", "text", (), False),
            ("email", "Email", "text", (), False),
            ("segment", "Segment", "select", ("Enterprise", "Mid-market", "SMB", "Individual"), False),
            ("status", "Status", "select", ("active", "at_risk", "churned", "prospect"), False),
            ("value", "Annual value", "number", (), False),
            ("last_contact", "Last contact", "date", (), False),
        ],
    },
    "project_milestones": {
        "label": "Project milestones",
        "columns": [
            ("milestone", "Milestone", "text", (), True),
            ("owner", "Owner", "text", (), False),
            ("status", "Status", "select", ("not_started", "in_progress", "waiting", "blocked", "done"), True),
            ("start_date", "Start", "date", (), False),
            ("due_date", "Due", "date", (), False),
            ("notes", "Notes", "text", (), False),
        ],
    },
    "expense_log": {
        "label": "Expense log",
        "columns": [
            ("date", "Date", "date", (), True),
            ("payee", "Payee", "text", (), True),
            ("category", "Category", "select", ("Travel", "Software", "Office", "Marketing", "Professional fees", "Other"), True),
            ("amount", "Amount", "number", (), True),
            ("status", "Status", "select", ("not_started", "waiting", "done"), False),
            ("receipt", "Receipt filed", "checkbox", (), False),
            ("notes", "Notes", "text", (), False),
        ],
    },
    "content_calendar": {
        "label": "Content calendar",
        "columns": [
            ("title", "Title", "text", (), True),
            ("channel", "Channel", "select", ("Blog", "Newsletter", "Social", "Video", "Podcast"), False),
            ("owner", "Owner", "text", (), False),
            ("status", "Status", "select", ("not_started", "in_progress", "waiting", "published"), True),
            ("due_date", "Publish by", "date", (), False),
            ("notes", "Notes", "text", (), False),
        ],
    },
}


def template_columns(key: str) -> list[Col]:
    if key not in TEMPLATES:
        raise ValidationError("Unknown template.", details=[{"field": "template", "message": "Choose a listed template."}])
    return list(TEMPLATES[key]["columns"])


def catalogue() -> list[dict[str, Any]]:
    return [
        {
            "key": key,
            "label": t["label"],
            "columns": [{"key": c[0], "label": c[1], "type": c[2], "options": list(c[3]), "required": c[4]} for c in t["columns"]],
        }
        for key, t in TEMPLATES.items()
    ]


def due_key(columns: list[tuple[str, str]]) -> Optional[str]:
    """The date column that counts as the due date, if the tracker has one."""
    keys = {k for k, _ in columns}
    for k in DUE_KEYS:
        if k in keys:
            return k
    return None
