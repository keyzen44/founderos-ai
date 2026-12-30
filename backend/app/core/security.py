"""Password hashing, opaque session tokens and CSRF helpers.

- Passwords: bcrypt with a configurable work factor.
- Session and reset tokens: 256-bit random values. Only their SHA-256 digest is
  stored, so a database leak does not expose usable tokens.
"""

import hashlib
import hmac
import secrets
from functools import lru_cache

import bcrypt

from app.config import settings


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


@lru_cache(maxsize=1)
def _timing_dummy_hash() -> str:
    return hash_password("timing-equalisation-only-not-a-real-password")


def burn_password_time(password: str) -> None:
    """Run a bcrypt check against a dummy hash so unknown accounts take as long as real ones."""
    verify_password(password, _timing_dummy_hash())


def new_token() -> str:
    """Return a URL-safe random token with 256 bits of entropy."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def constant_time_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
