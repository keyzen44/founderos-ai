"""Audit trail writer.

Audit rows never store passwords, tokens, cookies or other secrets. Metadata keys
containing those markers are dropped before the row is written.
"""

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models.audit_log import AuditLog

_SENSITIVE_MARKERS = ("password", "token", "secret", "csrf", "cookie", "authorization")


def _sanitize(metadata: Optional[dict[str, Any]]) -> Optional[str]:
    if not metadata:
        return None
    safe = {
        key: value
        for key, value in metadata.items()
        if not any(marker in key.lower() for marker in _SENSITIVE_MARKERS)
    }
    return json.dumps(safe, default=str, sort_keys=True) if safe else None


def record_audit(
    db: Session,
    *,
    action: str,
    actor_user_id: Optional[int] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> None:
    """Stage an audit row. The caller commits it together with the business change."""
    db.add(
        AuditLog(
            created_at=utcnow(),
            action=action,
            actor_user_id=actor_user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            ip_address=(ip_address or "")[:64] or None,
            details_json=_sanitize(metadata),
        )
    )
