"""Provider adapters. The app must keep working when no model is reachable.

Every call either returns validated data or raises AIUnavailable with a plain reason.
Prompt text and model output are never written to logs.
"""

import json
from typing import Any, Callable, Optional, Protocol

import httpx

from app.config import settings

STATUS_TIMEOUT_SECONDS = 2.0


class AIUnavailable(Exception):
    """Raised when the model cannot answer. The message is safe to show to users."""

    def __init__(self, reason: str, code: str = "unavailable"):
        super().__init__(reason)
        self.reason = reason
        self.code = code


class Provider(Protocol):
    name: str

    def check(self) -> dict[str, Any]: ...

    def chat_json(self, system: str, user: str) -> dict[str, Any]: ...


# Overridable in tests so no real network call is needed.
_transport: Optional[httpx.BaseTransport] = None


def _client(timeout: float) -> httpx.Client:
    return httpx.Client(base_url=settings.ollama_base_url, timeout=timeout, transport=_transport)


class OllamaProvider:
    name = "ollama"

    def __init__(self, model: str, timeout_seconds: int):
        self.model = model
        self.timeout_seconds = timeout_seconds

    def check(self) -> dict[str, Any]:
        base = {"provider": "ollama", "model": self.model, "base_url": settings.ollama_base_url}
        try:
            with _client(STATUS_TIMEOUT_SECONDS) as client:
                response = client.get("/api/tags")
        except httpx.HTTPError:
            return {**base, "state": "unavailable", "reason": "Ollama is not reachable at the configured address.", "models": [], "model_installed": False}
        if response.status_code != 200:
            return {**base, "state": "unavailable", "reason": f"Ollama answered with status {response.status_code}.", "models": [], "model_installed": False}
        try:
            names = [m.get("name", "") for m in response.json().get("models", [])]
        except (ValueError, AttributeError):
            return {**base, "state": "unavailable", "reason": "Ollama returned an unexpected reply.", "models": [], "model_installed": False}
        installed = any(n == self.model or n.split(":")[0] == self.model for n in names)
        if not installed:
            return {**base, "state": "unavailable", "reason": f"The model '{self.model}' is not installed in Ollama.", "models": names, "model_installed": False}
        return {**base, "state": "connected", "reason": "", "models": names, "model_installed": True}

    def chat_json(self, system: str, user: str) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        try:
            with _client(self.timeout_seconds) as client:
                response = client.post("/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise AIUnavailable("The model took too long to answer. Try again.", code="timeout") from exc
        except httpx.HTTPError as exc:
            raise AIUnavailable("Ollama is not reachable right now.") from exc
        if response.status_code != 200:
            raise AIUnavailable(f"Ollama answered with status {response.status_code}.")
        try:
            content = response.json()["message"]["content"]
            parsed = json.loads(content)
        except (ValueError, KeyError, TypeError) as exc:
            raise AIUnavailable("The model returned output that is not valid JSON.", code="invalid_output") from exc
        if not isinstance(parsed, dict):
            raise AIUnavailable("The model returned output in the wrong shape.", code="invalid_output")
        return parsed


class NoProvider:
    name = "none"

    def check(self) -> dict[str, Any]:
        return {"provider": "none", "model": "", "base_url": "", "state": "unavailable", "reason": "AI is turned off (AI_PROVIDER=none).", "models": [], "model_installed": False}

    def chat_json(self, system: str, user: str) -> dict[str, Any]:
        raise AIUnavailable("AI is turned off on this server.")


class NotYetSupported:
    """Placeholder for an external provider that has no adapter yet. It never pretends to work."""

    def __init__(self, name: str):
        self.name = name

    def check(self) -> dict[str, Any]:
        return {"provider": self.name, "model": "", "base_url": "", "state": "unavailable", "reason": f"The {self.name} adapter is not built yet. Use Ollama or turn AI off.", "models": [], "model_installed": False}

    def chat_json(self, system: str, user: str) -> dict[str, Any]:
        raise AIUnavailable(f"The {self.name} adapter is not built yet.")


def get_provider() -> Provider:
    if settings.ai_provider == "ollama":
        return OllamaProvider(settings.ollama_model, settings.ollama_timeout_seconds)
    if settings.ai_provider == "none":
        return NoProvider()
    return NotYetSupported(settings.ai_provider)


def run_structured(provider: Provider, system: str, user: str, validate: Callable[[dict[str, Any]], Any]) -> Any:
    """Call the model, then validate its JSON. Invalid output is rejected, never shown raw."""
    raw = provider.chat_json(system, user)
    try:
        return validate(raw)
    except (ValueError, TypeError, KeyError) as exc:
        raise AIUnavailable("The model's answer did not match the expected format. Nothing was saved.", code="invalid_output") from exc
