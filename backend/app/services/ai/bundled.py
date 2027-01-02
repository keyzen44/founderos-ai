"""Bundled local model: runs a small open model inside the app with llama-cpp-python. No separate server, no account.

The model file is downloaded once into backend/data/models and checked against a pinned SHA-256
before it is ever loaded. Until the URL and hash are pinned (see MODEL below), this provider
reports itself unavailable and nothing is downloaded.
"""

import hashlib
import importlib
import json
import logging
from pathlib import Path
from typing import Any, Optional

import httpx

from app.services.ai.provider import STATUS_TIMEOUT_SECONDS, AIUnavailable

log = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).resolve().parents[3] / "data" / "models"

# Pinned model. Both fields must be filled from a download that was checked by hand.
# Leaving url or sha256 as None keeps this provider unavailable and downloads nothing.
MODEL: dict[str, Optional[str]] = {
    "name": "bundled-small",
    "file": "bundled-small.gguf",
    "url": None,
    "sha256": None,
}

N_CTX = 4096
DOWNLOAD_CHUNK = 1024 * 1024


def model_path() -> Path:
    return MODELS_DIR / str(MODEL["file"])


def _pinned() -> bool:
    return bool(MODEL.get("url") and MODEL.get("sha256"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(DOWNLOAD_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _llama_available() -> bool:
    try:
        importlib.import_module("llama_cpp")
    except ImportError:
        return False
    return True


def status() -> dict[str, Any]:
    """Return a state the settings and status pages can show. Never downloads."""
    base = {"provider": "bundled", "model": MODEL["name"], "base_url": "", "models": [], "model_installed": False}
    if not _pinned():
        return {**base, "state": "unavailable", "reason": "The bundled model is not set up for this version yet."}
    if not _llama_available():
        return {**base, "state": "unavailable", "reason": "The local model runtime is not installed. Run the launcher with the bundled option."}
    path = model_path()
    if not path.exists():
        return {**base, "state": "unavailable", "reason": "The bundled model has not been downloaded yet."}
    if _sha256(path) != MODEL["sha256"]:
        return {**base, "state": "unavailable", "reason": "The bundled model file does not match its checksum. It was not loaded."}
    return {**base, "state": "connected", "reason": "", "models": [MODEL["file"]], "model_installed": True}


def download(dest_dir: Path = MODELS_DIR, transport: Optional[httpx.BaseTransport] = None) -> Path:
    """Download the pinned model once. Writes to a temporary file and keeps it only if the checksum matches."""
    if not _pinned():
        raise AIUnavailable("The bundled model is not pinned for this version, so nothing was downloaded.", code="unavailable")
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / str(MODEL["file"])
    if target.exists() and _sha256(target) == MODEL["sha256"]:
        return target
    tmp = target.with_suffix(".part")
    with httpx.Client(follow_redirects=True, timeout=httpx.Timeout(30.0, read=120.0), transport=transport) as client:
        with client.stream("GET", str(MODEL["url"])) as response:
            response.raise_for_status()
            with tmp.open("wb") as handle:
                for chunk in response.iter_bytes(DOWNLOAD_CHUNK):
                    handle.write(chunk)
    if _sha256(tmp) != MODEL["sha256"]:
        tmp.unlink(missing_ok=True)
        raise AIUnavailable("The downloaded model did not match its checksum, so it was discarded.", code="unavailable")
    tmp.replace(target)
    return target


class BundledProvider:
    name = "bundled"

    def __init__(self, timeout_seconds: int):
        self.timeout_seconds = timeout_seconds
        self._llm: Any = None

    def check(self) -> dict[str, Any]:
        return status()

    def _load(self) -> Any:
        if self._llm is not None:
            return self._llm
        state = status()
        if state["state"] != "connected":
            raise AIUnavailable(state["reason"])
        llama_cpp = importlib.import_module("llama_cpp")
        self._llm = llama_cpp.Llama(model_path=str(model_path()), n_ctx=N_CTX, verbose=False)
        return self._llm

    def chat_json(self, system: str, user: str) -> dict[str, Any]:
        llm = self._load()
        try:
            reply = llm.create_chat_completion(
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                response_format={"type": "json_object"},
                temperature=0,
                max_tokens=1024,
            )
            content = reply["choices"][0]["message"]["content"]
            parsed = json.loads(content)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIUnavailable("The model returned output that is not valid JSON.", code="invalid_output") from exc
        except Exception as exc:  # the runtime raises its own errors; never show them raw
            log.warning("bundled model call failed: %s", type(exc).__name__)
            raise AIUnavailable("The local model could not answer. Try again.") from exc
        if not isinstance(parsed, dict):
            raise AIUnavailable("The model returned output in the wrong shape.", code="invalid_output")
        return parsed
