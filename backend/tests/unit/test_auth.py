"""Minimal smoke tests for the password hashing primitives.

The main, end-to-end authentication tests live in ``test_auth_real.py``; this
file is kept as a lightweight sanity check on the hashing helpers themselves
and as a stable import target for older tooling that references it.
"""

import pytest
from app.services.user_service import hash_password, verify_password


def test_hash_password_returns_bcrypt_format():
    hashed = hash_password("CorrectHorseBattery9!")
    # bcrypt identifiers are $2a$, $2b$, or $2y$.
    assert hashed.startswith("$2") and hashed.count("$") >= 3


def test_verify_password_accepts_correct_and_rejects_wrong():
    password = "CorrectHorseBattery9!"
    hashed = hash_password(password)

    assert verify_password(password, hashed) is True
    assert verify_password("wrong_password", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password(password, "") is False


if __name__ == "__main__":
    pytest.main([__file__])
