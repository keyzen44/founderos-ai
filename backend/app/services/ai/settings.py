"""Model settings the founder can change in the app. No secrets are stored here."""

import ipaddress
import re
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.core.errors import PermissionDenied, ValidationError
from app.core.time import utcnow
from app.dependencies import AuthContext
from app.models.ai import AISettings
from app.services.ai.provider import SETTINGS_ROW_ID, effective_config, get_provider

MANAGE = "ai:manage"
PROVIDERS = ("ollama", "bundled", "none")  # "openai" is listed in config but has no adapter yet, so it is not selectable.
MODEL_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,100}$")


def _fail(field: str, message: str) -> None:
    raise ValidationError(message, details=[{"field": field, "message": message}])


def check_base_url(value: str) -> str:
    """Only a local, private or single-label (service-name) address is accepted, so the server cannot be pointed at internet hosts."""
    url = value.strip().rstrip("/")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        _fail("base_url", "Use an http:// or https:// address without credentials.")
    host = parsed.hostname
    if host == "localhost":
        return url
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if "." in host:
            _fail("base_url", "Use localhost, a private IP address, or a service name on your own network.")
        return url  # single-label name, such as a Docker service name
    if ip.is_loopback or ip.is_private:
        return url
    _fail("base_url", "Public addresses are not allowed for the model server.")


def current(db: Session, ctx: AuthContext) -> dict[str, Any]:
    cfg = effective_config(db)
    return {**cfg, "providers": list(PROVIDERS), "can_edit": MANAGE in ctx.permissions}


def update(db: Session, ctx: AuthContext, data: dict[str, Any]) -> dict[str, Any]:
    if MANAGE not in ctx.permissions:
        raise PermissionDenied("Only the founder can change AI settings.")
    current_cfg = effective_config(db)
    provider = data.get("provider", current_cfg["provider"])
    if provider not in PROVIDERS:
        _fail("provider", "Choose Ollama, the bundled model, or AI off. Other providers are not built yet.")
    model = str(data.get("model", current_cfg["model"])).strip()
    if not MODEL_RE.match(model):
        _fail("model", "Use letters, numbers and . _ : / - only (up to 100 characters).")
    base_url = check_base_url(str(data.get("base_url", current_cfg["base_url"])))
    timeout = int(data.get("timeout_seconds", current_cfg["timeout_seconds"]))
    if not 5 <= timeout <= 300:
        _fail("timeout_seconds", "Choose a timeout between 5 and 300 seconds.")

    row = db.get(AISettings, SETTINGS_ROW_ID)
    if row is None:
        row = AISettings(id=SETTINGS_ROW_ID, provider=provider, model=model, base_url=base_url, timeout_seconds=timeout)
        db.add(row)
    else:
        row.provider, row.model, row.base_url, row.timeout_seconds = provider, model, base_url, timeout
    row.updated_by = ctx.user.id
    row.updated_at = utcnow()
    db.commit()
    from app.services.ai.service import record

    record(db, ctx, "settings.update", provider, "completed", f"model={model}")
    return current(db, ctx)


def connection(db: Session) -> dict[str, Any]:
    return get_provider(db).check()
