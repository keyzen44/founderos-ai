import hashlib
import sys
import types

import httpx
import pytest

from app.services.ai import bundled
from app.services.ai.provider import AIUnavailable

PAYLOAD = b"fake-gguf-bytes"
SHA = hashlib.sha256(PAYLOAD).hexdigest()


@pytest.fixture()
def pinned(monkeypatch, tmp_path):
    monkeypatch.setattr(bundled, "MODELS_DIR", tmp_path)
    monkeypatch.setitem(bundled.MODEL, "url", "https://example.invalid/model.gguf")
    monkeypatch.setitem(bundled.MODEL, "sha256", SHA)
    return tmp_path


@pytest.fixture()
def runtime(monkeypatch):
    """A stand-in for llama_cpp. The reply is set per test."""
    state = {"reply": '{"text": "ok"}', "loaded": 0}

    class Llama:
        def __init__(self, model_path, n_ctx, verbose):
            state["loaded"] += 1

        def create_chat_completion(self, **kwargs):
            return {"choices": [{"message": {"content": state["reply"]}}]}

    module = types.ModuleType("llama_cpp")
    module.Llama = Llama
    monkeypatch.setitem(sys.modules, "llama_cpp", module)
    return state


def _transport(body: bytes) -> httpx.MockTransport:
    return httpx.MockTransport(lambda request: httpx.Response(200, content=body))


def test_unpinned_model_never_downloads(monkeypatch, tmp_path):
    monkeypatch.setattr(bundled, "MODELS_DIR", tmp_path)
    assert bundled.status()["state"] == "unavailable"
    with pytest.raises(AIUnavailable, match="not pinned"):
        bundled.download(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_missing_runtime_is_reported(pinned, monkeypatch):
    monkeypatch.setitem(sys.modules, "llama_cpp", None)
    assert "runtime is not installed" in bundled.status()["reason"]


def test_download_keeps_the_file_only_when_the_checksum_matches(pinned, monkeypatch):
    path = bundled.download(pinned, transport=_transport(PAYLOAD))
    assert path.read_bytes() == PAYLOAD
    assert not (pinned / "bundled-small.part").exists()


def test_bad_download_is_discarded(pinned, monkeypatch):
    with pytest.raises(AIUnavailable, match="checksum"):
        bundled.download(pinned, transport=_transport(b"tampered"))
    assert not (pinned / bundled.MODEL["file"]).exists()
    assert not (pinned / "bundled-small.part").exists()


def test_status_connects_once_the_verified_file_exists(pinned, runtime):
    (pinned / bundled.MODEL["file"]).write_bytes(PAYLOAD)
    assert bundled.status()["state"] == "connected"


def test_a_file_that_fails_the_checksum_is_not_loaded(pinned, runtime):
    (pinned / bundled.MODEL["file"]).write_bytes(b"swapped")
    assert bundled.status()["state"] == "unavailable"
    with pytest.raises(AIUnavailable, match="checksum"):
        bundled.BundledProvider(30).chat_json("sys", "user")
    assert runtime["loaded"] == 0


def test_chat_returns_parsed_json(pinned, runtime):
    (pinned / bundled.MODEL["file"]).write_bytes(PAYLOAD)
    assert bundled.BundledProvider(30).chat_json("sys", "user") == {"text": "ok"}


def test_invalid_json_from_the_model_is_rejected(pinned, runtime):
    (pinned / bundled.MODEL["file"]).write_bytes(PAYLOAD)
    runtime["reply"] = "not json"
    with pytest.raises(AIUnavailable) as err:
        bundled.BundledProvider(30).chat_json("sys", "user")
    assert err.value.code == "invalid_output"


def test_runtime_errors_are_not_shown_raw(pinned, runtime, monkeypatch):
    (pinned / bundled.MODEL["file"]).write_bytes(PAYLOAD)
    provider = bundled.BundledProvider(30)
    provider._llm = types.SimpleNamespace(create_chat_completion=lambda **k: (_ for _ in ()).throw(RuntimeError("secret internals")))
    with pytest.raises(AIUnavailable) as err:
        provider.chat_json("sys", "user")
    assert "secret" not in err.value.reason


def test_provider_is_selectable_in_settings():
    from app.services.ai import settings

    assert "bundled" in settings.PROVIDERS
