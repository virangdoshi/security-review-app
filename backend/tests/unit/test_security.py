"""Unit tests for ``app.security`` helpers and password hashing primitives.

Note: password hashing / verification are tested here at the unit level; the
end-to-end login/registration flow is covered in ``test_auth_real.py``.
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest
from app.security import (
    generate_secure_token,
    get_client_ip,
    is_safe_redirect_url,
    rate_limit_key,
    validate_api_key_format,
    validate_email,
)
from app.services.user_service import hash_password, verify_password


class TestSecureToken:
    def test_generate_secure_token_length_scales(self):
        short = generate_secure_token(16)
        long_ = generate_secure_token(64)
        assert isinstance(short, str) and isinstance(long_, str)
        assert len(long_) > len(short)

    def test_generate_secure_token_is_unique(self):
        assert generate_secure_token(32) != generate_secure_token(32)


class TestPasswordHashing:
    def test_hash_format_is_bcrypt(self):
        hashed = hash_password("CorrectHorseBattery9!")
        # bcrypt identifiers: $2a$, $2b$, $2y$.
        assert hashed.startswith("$2") and hashed.count("$") >= 3

    def test_each_hash_uses_fresh_salt(self):
        password = "CorrectHorseBattery9!"
        h1 = hash_password(password)
        h2 = hash_password(password)
        assert h1 != h2
        assert verify_password(password, h1)
        assert verify_password(password, h2)

    def test_verify_rejects_wrong_password_and_malformed_hash(self):
        hashed = hash_password("CorrectHorseBattery9!")
        assert verify_password("CorrectHorseBattery9!", hashed) is True
        assert verify_password("nope", hashed) is False
        # Malformed stored hash must not raise — it must just fail.
        assert verify_password("anything", "not-a-bcrypt-hash") is False
        assert verify_password("", hashed) is False
        assert verify_password("x", "") is False


class TestValidateEmail:
    @pytest.mark.parametrize(
        "email",
        [
            "test@example.com",
            "user.name@domain.co.uk",
            "user+tag@example.org",
            "12345@domain.com",
        ],
    )
    def test_accepts_valid_addresses(self, email):
        assert validate_email(email) is True

    @pytest.mark.parametrize(
        "email",
        [
            "invalid-email",
            "@domain.com",
            "user@",
            "user@domain",
            "",
        ],
    )
    def test_rejects_invalid_addresses(self, email):
        assert validate_email(email) is False


class TestValidateApiKeyFormat:
    def test_openai_shape(self):
        assert validate_api_key_format("sk-" + "a" * 30, "openai") is True
        assert validate_api_key_format("nope", "openai") is False

    def test_anthropic_shape(self):
        assert validate_api_key_format("sk-ant-" + "a" * 30, "anthropic") is True
        assert validate_api_key_format("sk-" + "a" * 30, "anthropic") is False

    def test_generic_rejects_short(self):
        assert validate_api_key_format("short", "other") is False
        assert validate_api_key_format("a" * 20, "other") is True


class TestRateLimitKey:
    def test_key_has_hourly_bucket(self):
        key = rate_limit_key("user123")
        parts = key.split(":")
        assert parts[0] == "rate_limit"
        assert parts[1] == "user123"
        # 10-digit YYYYMMDDHH bucket.
        assert len(parts[2]) == 10 and parts[2].isdigit()


class TestSafeRedirectUrl:
    def test_relative_urls_are_safe(self):
        assert is_safe_redirect_url("/") is True
        assert is_safe_redirect_url("/api/users") is True

    def test_protocol_relative_is_unsafe(self):
        assert is_safe_redirect_url("//evil.com/path") is False

    def test_absolute_urls_require_allowlist(self):
        assert is_safe_redirect_url("https://evil.com") is False
        with patch.dict(os.environ, {"ALLOWED_REDIRECT_DOMAINS": "example.com"}):
            assert is_safe_redirect_url("https://example.com/a") is True
            assert is_safe_redirect_url("https://evil.com") is False

    def test_empty_is_unsafe(self):
        assert is_safe_redirect_url("") is False


class TestGetClientIp:
    def _make_request(self, headers=None, host="192.168.1.100"):
        req = MagicMock()
        req.headers = headers or {}
        req.client = MagicMock()
        req.client.host = host
        return req

    def test_falls_back_to_client_host(self):
        req = self._make_request()
        assert get_client_ip(req) == "192.168.1.100"

    def test_uses_first_x_forwarded_for(self):
        req = self._make_request(
            headers={"X-Forwarded-For": "203.0.113.1, 192.168.1.100"}
        )
        assert get_client_ip(req) == "203.0.113.1"

    def test_uses_x_real_ip_when_xff_absent(self):
        req = self._make_request(headers={"X-Real-IP": "203.0.113.2"})
        assert get_client_ip(req) == "203.0.113.2"

    def test_returns_unknown_when_no_client(self):
        req = self._make_request()
        req.client = None
        assert get_client_ip(req) == "unknown"
