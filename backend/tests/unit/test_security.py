"""
Unit tests for security utilities
"""

import os
from unittest.mock import MagicMock, patch

from app.security import (generate_secure_token, get_client_ip, hash_password,
                          is_safe_url, rate_limit_key, sanitize_input,
                          validate_api_key_format, validate_email,
                          verify_password)


class TestSecurityUtils:
    """Test security utility functions"""
    
    def test_generate_secure_token(self):
        """Test secure token generation"""
        token = generate_secure_token(32)
        assert isinstance(token, str)
        assert len(token) >= 32
        
        # Test different lengths
        token_16 = generate_secure_token(16)
        token_64 = generate_secure_token(64)
        assert len(token_16) < len(token_64)
    
    def test_hash_password(self):
        """Test password hashing"""
        password = "test_password_123"
        hashed = hash_password(password)
        
        assert isinstance(hashed, str)
        assert ":" in hashed  # salt:hash format
        assert len(hashed) > len(password)
        
        # Different passwords should produce different hashes
        hashed2 = hash_password("different_password")
        assert hashed != hashed2
        
        # Same password should produce different hashes (due to salt)
        hashed3 = hash_password(password)
        assert hashed != hashed3
    
    def test_verify_password(self):
        """Test password verification"""
        password = "test_password_123"
        hashed = hash_password(password)
        
        # Correct password should verify
        assert verify_password(password, hashed) is True
        
        # Wrong password should not verify
        assert verify_password("wrong_password", hashed) is False
        
        # Invalid hash format should not verify
        assert verify_password(password, "invalid_hash") is False
    
    def test_sanitize_input(self):
        """Test input sanitization"""
        # Test dangerous characters
        dangerous_input = "<script>alert('xss')</script>"
        sanitized = sanitize_input(dangerous_input)
        assert "<script>" not in sanitized
        assert "alert" in sanitized  # content preserved but tags removed
        
        # Test null/empty input
        assert sanitize_input(None) == ""
        assert sanitize_input("") == ""
        
        # Test normal input
        normal_input = "This is normal text"
        assert sanitize_input(normal_input) == normal_input
        
        # Test mixed dangerous characters
        mixed_input = "Hello <world> & 'test' \"quotes\""
        sanitized = sanitize_input(mixed_input)
        assert "Hello" in sanitized
        assert "<" not in sanitized
        assert ">" not in sanitized
    
    def test_validate_email(self):
        """Test email validation"""
        # Valid emails
        valid_emails = [
            "test@example.com",
            "user.name@domain.co.uk",
            "user+tag@example.org",
            "12345@domain.com"
        ]
        
        for email in valid_emails:
            assert validate_email(email) is True
        
        # Invalid emails
        invalid_emails = [
            "invalid-email",
            "@domain.com",
            "user@",
            "user..name@domain.com",
            "user@domain",
            ""
        ]
        
        for email in invalid_emails:
            assert validate_email(email) is False
    
    def test_validate_api_key_format(self):
        """Test API key format validation"""
        # OpenAI keys
        valid_openai = "sk-1234567890abcdef1234567890abcdef12345678"
        assert validate_api_key_format(valid_openai, "openai") is True
        
        invalid_openai = "invalid-key"
        assert validate_api_key_format(invalid_openai, "openai") is False
        
        # Anthropic keys
        valid_anthropic = "sk-ant-1234567890abcdef1234567890abcdef12345678"
        assert validate_api_key_format(valid_anthropic, "anthropic") is True
        
        # Generic validation
        generic_key = "1234567890abcdef1234567890abcdef"
        assert validate_api_key_format(generic_key, "unknown") is True
        
        # Too short
        short_key = "123"
        assert validate_api_key_format(short_key, "openai") is False
    
    def test_rate_limit_key(self):
        """Test rate limit key generation"""
        with patch('app.security.datetime') as mock_datetime:
            mock_datetime.utcnow.return_value.strftime.return_value = "2023121514"
            
            key = rate_limit_key("user123")
            expected = "rate_limit:user123:2023121514"
            assert key == expected
    
    def test_is_safe_url(self):
        """Test URL safety validation"""
        # Safe relative URLs
        safe_urls = ["/", "/api/users", "/dashboard"]
        for url in safe_urls:
            assert is_safe_url(url) is True
        
        # Unsafe URLs
        unsafe_urls = [
            "http://evil.com",
            "https://phishing.com",
            "//evil.com",
            ""
        ]
        for url in unsafe_urls:
            assert is_safe_url(url) is False
        
        # Test with allowed domains
        with patch.dict(os.environ, {"ALLOWED_DOMAINS": "example.com,trusted.com"}):
            assert is_safe_url("https://example.com/path") is True
            assert is_safe_url("http://trusted.com/api") is True
            assert is_safe_url("https://evil.com") is False
    
    def test_get_client_ip(self):
        """Test client IP extraction"""
        # Mock request
        mock_request = MagicMock()
        mock_request.headers = {}
        mock_request.client = MagicMock()
        mock_request.client.host = "192.168.1.100"
        
        assert get_client_ip(mock_request) == "192.168.1.100"
        
        # Test with X-Forwarded-For header
        mock_request.headers = {"X-Forwarded-For": "203.0.113.1, 192.168.1.100"}
        assert get_client_ip(mock_request) == "203.0.113.1"
        
        # Test with X-Real-IP header
        mock_request.headers = {"X-Real-IP": "203.0.113.2"}
        assert get_client_ip(mock_request) == "203.0.113.2"
        
        # Test no client
        mock_request.client = None
        assert get_client_ip(mock_request) == "unknown"
