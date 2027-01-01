import pytest

from app.core.errors import RateLimitedError
from app.core.rate_limit import RateLimiter
from app.core.security import constant_time_equal, hash_password, hash_token, new_token, verify_password


def test_password_hash_verifies_and_is_not_plaintext():
    stored = hash_password("correct horse battery")
    assert stored != "correct horse battery"
    assert stored.startswith("$2")
    assert verify_password("correct horse battery", stored)
    assert not verify_password("wrong password", stored)


def test_verify_password_tolerates_malformed_hash():
    assert verify_password("anything", "not-a-bcrypt-hash") is False


def test_tokens_are_random_and_only_hashes_are_comparable():
    a, b = new_token(), new_token()
    assert a != b
    assert len(a) >= 40
    digest = hash_token(a)
    assert digest != a
    assert len(digest) == 64
    assert hash_token(a) == digest


def test_constant_time_equal_is_strict():
    assert constant_time_equal("abc", "abc")
    assert not constant_time_equal("abc", "abd")
    assert not constant_time_equal("abc", "ab")


def test_rate_limiter_blocks_after_limit_per_key():
    limiter = RateLimiter()
    for _ in range(3):
        limiter.hit("k", 3, 60)
    with pytest.raises(RateLimitedError):
        limiter.hit("k", 3, 60)
    limiter.hit("other", 3, 60)  # separate key unaffected


def test_audit_metadata_drops_secret_like_keys():
    from app.core.audit import _sanitize

    cleaned = _sanitize({"reason": "bad_password", "new_password": "x", "reset_token": "y", "csrf_token": "z", "from": "A"})
    assert cleaned is not None
    assert "new_password" not in cleaned and "reset_token" not in cleaned and "csrf" not in cleaned
    assert '"reason": "bad_password"' in cleaned and '"from": "A"' in cleaned


def test_idle_keys_are_forgotten_so_memory_does_not_grow_without_limit(monkeypatch):
    from app.core import rate_limit as rl

    clock = [1000.0]
    monkeypatch.setattr(rl.time, "monotonic", lambda: clock[0])
    limiter = RateLimiter(max_tracked_keys=50)
    for i in range(50):
        limiter.hit(f"client-{i}", 5, 60)
    assert limiter.tracked_keys() == 50

    clock[0] += 61  # every window has passed
    limiter.hit("new-client", 5, 60)
    assert limiter.tracked_keys() == 1


def test_active_keys_are_kept_when_the_table_is_pruned(monkeypatch):
    from app.core import rate_limit as rl

    clock = [1000.0]
    monkeypatch.setattr(rl.time, "monotonic", lambda: clock[0])
    limiter = RateLimiter(max_tracked_keys=3)
    limiter.hit("busy", 2, 60)
    limiter.hit("busy", 2, 60)  # at the limit now
    limiter.hit("idle-a", 2, 60)
    limiter.hit("idle-b", 2, 60)
    clock[0] += 30
    limiter.hit("newcomer", 2, 60)  # triggers pruning
    with __import__("pytest").raises(RateLimitedError):
        limiter.hit("busy", 2, 60)  # still tracked, still limited
