"""Document templates for the nine document types.

Markup: a line starting "# " is a heading, "## " a subheading, "- " a bullet.
Placeholders are filled from the form fields; missing fields become blank.
"""

from typing import Any

from app.core.errors import ValidationError
from app.core.work import DOCUMENT_TYPES

TYPE_LABELS = {
    "memo": "Memo",
    "letter": "Letter",
    "proposal": "Proposal",
    "board_update": "Board update",
    "meeting_minutes": "Meeting minutes",
    "policy": "Policy",
    "statement_of_work": "Statement of work",
    "report": "Report",
    "one_pager": "One-pager",
}

TEMPLATES: dict[str, str] = {
    "memo": (
        "# Memo: {title}\n\nTo: {recipient}\nFrom: {author}\nDate: {date}\n\n"
        "## Summary\n\nState the point in two sentences.\n\n"
        "## Background\n\nWhat the reader needs to know.\n\n"
        "## Decision requested\n\n- "
    ),
    "letter": (
        "{date}\n\n{recipient}\n\nDear {recipient},\n\n"
        "Write the body of the letter here.\n\n"
        "Yours sincerely,\n\n{author}"
    ),
    "proposal": (
        "# {title}\n\nPrepared for {recipient} by {organisation}\n\n"
        "## Problem\n\n## Proposed approach\n\n"
        "## Scope\n\n- \n\n## Timeline\n\n## Investment\n\n"
        "## Next steps\n\n- "
    ),
    "board_update": (
        "# Board update: {title}\n\nDate: {date}\n\n"
        "## Highlights\n\n- \n\n## Metrics\n\n"
        "## Risks\n\n- \n\n## Asks of the board\n\n- "
    ),
    "meeting_minutes": (
        "# Minutes: {title}\n\nDate: {date}\nAttendees: {recipient}\n\n"
        "## Agenda\n\n- \n\n## Discussion\n\n"
        "## Decisions\n\n- \n\n## Actions\n\n- "
    ),
    "policy": (
        "# {title}\n\nEffective: {date}\nOwner: {author}\n\n"
        "## Purpose\n\n## Scope\n\n## Policy\n\n- \n\n"
        "## Review\n\nThis policy is reviewed once a year."
    ),
    "statement_of_work": (
        "# Statement of work: {title}\n\nFor: {recipient}\nFrom: {organisation}\nDate: {date}\n\n"
        "## Background\n\n## Deliverables\n\n- \n\n## Out of scope\n\n- \n\n"
        "## Schedule\n\n## Fees and payment\n\n## Acceptance"
    ),
    "report": (
        "# {title}\n\n{date}\n\n"
        "## Executive summary\n\n## Findings\n\n- \n\n"
        "## Recommendations\n\n- \n\n## Appendix"
    ),
    "one_pager": (
        "# {title}\n\n{organisation}\n\n"
        "## The problem\n\n## Our answer\n\n## Why now\n\n- \n\n## The ask"
    ),
}

FIELD_LABELS = {
    "recipient": "Recipient or audience",
    "author": "Author",
    "organisation": "Organisation",
    "date": "Date",
}


class _Safe(dict):
    def __missing__(self, key: str) -> str:
        return ""


def render_template(doc_type: str, fields: dict[str, Any]) -> str:
    if doc_type not in TEMPLATES:
        raise ValidationError("Unknown document type.", details=[{"field": "doc_type", "message": "Choose a listed type."}])
    values = _Safe({k: str(v or "").strip() for k, v in fields.items() if k in FIELD_LABELS or k == "title"})
    return TEMPLATES[doc_type].format_map(values)


def type_catalogue() -> list[dict[str, str]]:
    return [{"key": t, "label": TYPE_LABELS[t]} for t in DOCUMENT_TYPES]
