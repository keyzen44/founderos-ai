"""Email drafting from fixed templates.

Each kind has required facts and a sentence pattern. Each tone changes only
the greeting, the thanks line and the closing: no text is generated. Anything
that needs real wording (proofreading, rewriting, summarising) is an AI action
and belongs to Stage 8.
"""

from typing import Any

from app.core.errors import ValidationError

TONES: dict[str, dict[str, str]] = {
    "formal": {"greeting": "Dear {name},", "fallback": "Dear colleague,", "thanks": "Thank you for your time.", "close": "Yours sincerely,"},
    "friendly": {"greeting": "Hi {name},", "fallback": "Hi there,", "thanks": "Thanks so much for your time.", "close": "Best,"},
    "concise": {"greeting": "{name},", "fallback": "Hello,", "thanks": "Thanks.", "close": "Thanks,"},
    "warm": {"greeting": "Dear {name},", "fallback": "Dear friend,", "thanks": "I really appreciate your time.", "close": "With warm regards,"},
    "direct": {"greeting": "{name},", "fallback": "Hello,", "thanks": "Thanks.", "close": "Regards,"},
    "persuasive": {"greeting": "Dear {name},", "fallback": "Hello,", "thanks": "I believe this is worth both our time.", "close": "Kind regards,"},
}

# kind -> (required fields, subject pattern, body sentences)
KINDS: dict[str, tuple[tuple[str, ...], str, tuple[str, ...]]] = {
    "follow_up": (
        ("topic",),
        "Following up: {topic}",
        ("I wanted to follow up on {topic}.", "Could you let me know where things stand?"),
    ),
    "reminder": (
        ("topic", "date"),
        "Reminder: {topic}",
        ("This is a reminder about {topic}, due {date}.",),
    ),
    "invitation": (
        ("topic", "date", "time"),
        "Invitation: {topic}",
        ("I would like to invite you to {topic} on {date} at {time}{location_phrase}.", "Please let me know if you can attend."),
    ),
    "rescheduling": (
        ("topic", "old_date", "date"),
        "Rescheduling: {topic}",
        ("We need to move {topic} from {old_date} to {date}.", "Would that work for you? If not, please suggest another time."),
    ),
    "escalation": (
        ("topic", "date"),
        "Escalation: {topic}",
        ("I am raising {topic} so we can resolve it quickly. It was due {date}.", "Could we agree on next steps this week?"),
    ),
    "introduction": (
        ("topic", "other"),
        "Introduction: {other}",
        ("I would like to introduce {other} regarding {topic}.", "I think you would find it useful to speak."),
    ),
    "thank_you": (
        ("topic",),
        "Thank you: {topic}",
        ("Thank you for {topic}.",),
    ),
    "decline": (
        ("topic",),
        "Re: {topic}",
        ("Thank you for thinking of me.", "Unfortunately I am unable to take on {topic} at this time."),
    ),
    "status_update": (
        ("topic", "status"),
        "Status update: {topic}",
        ("Here is where {topic} stands: {status}.",),
    ),
}

FIELD_LABELS = {
    "name": "Recipient first name",
    "topic": "Topic",
    "date": "Date",
    "time": "Time",
    "location": "Location",
    "old_date": "Original date",
    "other": "Person or organisation",
    "status": "Current status",
    "signature": "Your name",
}


class _Safe(dict):
    def __missing__(self, key: str) -> str:
        return ""


def required_fields(kind: str) -> tuple[str, ...]:
    return KINDS[kind][0]


def validate(kind: str, tone: str, fields: dict[str, Any]) -> dict[str, str]:
    if kind not in KINDS:
        raise ValidationError("Unknown email type.", details=[{"field": "kind", "message": "Choose a listed email type."}])
    if tone not in TONES:
        raise ValidationError("Unknown tone.", details=[{"field": "tone", "message": "Choose a listed tone."}])
    clean = {k: str(v or "").strip() for k, v in fields.items() if k in FIELD_LABELS}
    missing = [f for f in required_fields(kind) if not clean.get(f)]
    if missing:
        raise ValidationError(
            "Some details are missing for this email.",
            details=[{"field": f, "message": f"{FIELD_LABELS[f]} is required."} for f in missing],
        )
    return clean


def render(kind: str, tone: str, fields: dict[str, str]) -> tuple[str, str]:
    """Return (subject, body). Deterministic: the same inputs always give the same text."""
    _, subject_pattern, sentences = KINDS[kind]
    style = TONES[tone]
    values = _Safe(fields)
    values["location_phrase"] = f" at {fields['location']}" if fields.get("location") else ""
    subject = subject_pattern.format_map(values)
    greeting = style["greeting"].format(name=fields["name"]) if fields.get("name") else style["fallback"]
    paragraphs = [greeting, " ".join(s.format_map(values) for s in sentences), style["thanks"], style["close"]]
    if fields.get("signature"):
        paragraphs.append(fields["signature"])
    return subject, "\n\n".join(paragraphs)


def subject_options(kind: str, fields: dict[str, str]) -> list[str]:
    """Three deterministic subject lines for the same email, in different shapes."""
    values = _Safe(fields)
    base = KINDS[kind][1].format_map(values)
    topic = fields.get("topic", "")
    options = [base]
    if topic:
        options.append(f"{topic[:1].upper()}{topic[1:]} — {kind.replace('_', ' ')}")
    options.append(f"Quick note on {topic}" if topic else base)
    seen: list[str] = []
    for option in options:
        if option not in seen:
            seen.append(option)
    return seen[:3]
