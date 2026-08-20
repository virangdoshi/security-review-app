"""User authentication and identity service.

This module is the single place where passwords are hashed / verified and
where user identity is loaded from the database. Routers and dependencies
must go through here rather than hashing passwords or querying ``UserTable``
directly, so that any future changes (SSO, password policy, lockout) have a
single implementation site.
"""

from __future__ import annotations

import logging
import os
import re
import uuid
from datetime import datetime
from typing import Optional

import bcrypt
from sqlalchemy.orm import Session

from app.database import UserTable

logger = logging.getLogger(__name__)

# Password policy.
#
# bcrypt truncates/rejects inputs longer than 72 bytes. We reject proactively
# at the policy layer so users get a clear error rather than a silent
# truncation (bcrypt>=5 raises ValueError on overlong inputs; bcrypt<4
# truncated silently — we don't want to depend on either behaviour).
_PASSWORD_MIN_LENGTH = 12
_PASSWORD_MAX_BYTES = 72

# bcrypt cost factor. 12 is a reasonable 2026 baseline for web apps; increase
# over time as hardware improves. Configurable via env so ops can turn it
# down in tests without touching code.
_BCRYPT_ROUNDS = int(os.getenv("BCRYPT_ROUNDS", "12"))


class InvalidPasswordError(ValueError):
    """Raised when a proposed password does not meet policy."""


class DuplicateEmailError(ValueError):
    """Raised when a registration conflicts with an existing email."""


def _password_bytes(password: str) -> bytes:
    """Encode a password for bcrypt, enforcing the 72-byte cap."""
    if not isinstance(password, str):
        raise InvalidPasswordError("Password must be a string.")
    b = password.encode("utf-8")
    if len(b) > _PASSWORD_MAX_BYTES:
        raise InvalidPasswordError(
            f"Password is too long (bcrypt allows at most {_PASSWORD_MAX_BYTES} UTF-8 bytes)."
        )
    return b


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)
    return bcrypt.hashpw(_password_bytes(password), salt).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    """Constant-time verify of a password against its stored hash.

    Returns False for any verification failure — including malformed stored
    hashes, overlong passwords, and missing inputs — so we never leak hash
    shape through a raised exception.
    """
    if not password or not password_hash:
        return False
    try:
        pw = _password_bytes(password)
    except InvalidPasswordError:
        return False
    try:
        return bcrypt.checkpw(pw, password_hash.encode("ascii"))
    except (ValueError, UnicodeDecodeError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """Return True if the stored hash should be upgraded on next login.

    Triggers a rehash when the stored cost factor is below the current target.
    """
    try:
        # bcrypt hashes have the form $2b$<cost>$<salt+hash>
        parts = password_hash.split("$")
        if len(parts) < 4:
            return True
        current_rounds = int(parts[2])
        return current_rounds < _BCRYPT_ROUNDS
    except (ValueError, IndexError):
        return True


def _dummy_verify() -> None:
    """Perform a bcrypt verification against a throwaway hash.

    Used on the "user not found" path so authentication response time does not
    leak which branch was taken.
    """
    try:
        bcrypt.checkpw(b"dummy", b"$2b$12$abcdefghijklmnopqrstuuS7b6aY5EtL0rbUa2i3TN6yK8Gv0o1rS")
    except Exception:
        # This is best-effort; an error still costs some time.
        pass


def validate_password_policy(password: str) -> None:
    """Enforce password policy; raises InvalidPasswordError on violation."""
    if not password or len(password) < _PASSWORD_MIN_LENGTH:
        raise InvalidPasswordError(
            f"Password must be at least {_PASSWORD_MIN_LENGTH} characters."
        )
    if len(password.encode("utf-8")) > _PASSWORD_MAX_BYTES:
        raise InvalidPasswordError(
            f"Password is too long (bcrypt allows at most {_PASSWORD_MAX_BYTES} UTF-8 bytes)."
        )
    if password.lower() == password or password.upper() == password:
        raise InvalidPasswordError(
            "Password must contain both uppercase and lowercase letters."
        )
    if not any(c.isdigit() for c in password):
        raise InvalidPasswordError("Password must contain at least one digit.")


_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def _normalise_email(email: str) -> str:
    if not email or not _EMAIL_RE.match(email):
        raise ValueError("Invalid email address.")
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> Optional[UserTable]:
    normalised = email.strip().lower() if email else ""
    if not normalised:
        return None
    return db.query(UserTable).filter(UserTable.email == normalised).first()


def get_user_by_id(db: Session, user_id: str) -> Optional[UserTable]:
    if not user_id:
        return None
    return db.query(UserTable).filter(UserTable.id == user_id).first()


def create_user(
    db: Session,
    *,
    email: str,
    password: str,
    name: Optional[str] = None,
    role: str = "user",
    is_superuser: bool = False,
) -> UserTable:
    """Create a new local-password user. Enforces password policy and uniqueness."""
    normalised_email = _normalise_email(email)
    validate_password_policy(password)

    if get_user_by_email(db, normalised_email) is not None:
        raise DuplicateEmailError(f"A user with email {normalised_email} already exists.")

    user = UserTable(
        id=str(uuid.uuid4()),
        email=normalised_email,
        name=(name or normalised_email.split("@", 1)[0]).strip() or normalised_email,
        role=role,
        password_hash=hash_password(password),
        is_active=True,
        is_superuser=is_superuser,
        created_at=datetime.utcnow(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Created user id=%s email=%s role=%s", user.id, user.email, user.role)
    return user


def ensure_dev_default_admin(db: Session) -> Optional[UserTable]:
    """Idempotently create the local-dev ``admin`` / ``admin`` user.

    Enabled by default when ENVIRONMENT is not production-like. In
    production/staging this is a no-op unless ``BOOTSTRAP_DEFAULT_ADMIN=true``
    is set explicitly. Set ``BOOTSTRAP_DEFAULT_ADMIN=false`` to disable in
    development. Credentials are overridable via ``BOOTSTRAP_ADMIN_EMAIL`` /
    ``BOOTSTRAP_ADMIN_PASSWORD`` (defaults: admin / admin).
    """
    from app.config import is_production_like

    flag = os.getenv("BOOTSTRAP_DEFAULT_ADMIN", "").strip().lower()
    if flag in ("0", "false", "no"):
        return None
    if is_production_like() and flag not in ("1", "true", "yes"):
        return None

    email = (os.getenv("BOOTSTRAP_ADMIN_EMAIL") or "admin").strip().lower()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or "admin"
    if not email or not password:
        return None

    existing = get_user_by_email(db, email)
    if existing is not None:
        return existing

    user = UserTable(
        id=str(uuid.uuid4()),
        email=email,
        name="Admin",
        role="admin",
        password_hash=hash_password(password),
        is_active=True,
        is_superuser=True,
        created_at=datetime.utcnow(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.warning(
        "Bootstrapped default admin user email=%s — change or disable "
        "(BOOTSTRAP_DEFAULT_ADMIN=false) before any shared deployment.",
        user.email,
    )
    return user


def authenticate_user(
    db: Session, *, email: str, password: str
) -> Optional[UserTable]:
    """Verify credentials and return the user on success, else None.

    Side effects on success:
    - Updates ``last_login``.
    - Rehashes the password if the stored hash is outdated.
    Returning ``None`` for any failure avoids leaking which of
    {user missing, wrong password, inactive} caused the failure.
    """
    user = get_user_by_email(db, email)
    if user is None:
        # Perform a dummy hash to keep the response time roughly constant
        # across the "no such user" and "wrong password" cases.
        _dummy_verify()
        return None

    if not user.password_hash:
        # Account exists but has no local password (e.g. legacy mock user, or
        # future SSO-only account). Refuse local-password login.
        return None

    if not verify_password(password, user.password_hash):
        return None

    if not user.is_active:
        return None

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    user.last_login = datetime.utcnow()
    db.commit()
    return user


def set_user_password(db: Session, user: UserTable, new_password: str) -> UserTable:
    """Set a new password and bump token_version to revoke outstanding JWTs."""
    validate_password_policy(new_password)
    user.password_hash = hash_password(new_password)
    user.token_version = int(getattr(user, "token_version", 0) or 0) + 1
    db.commit()
    db.refresh(user)
    logger.info("Password updated for user id=%s (token_version=%s)", user.id, user.token_version)
    return user
