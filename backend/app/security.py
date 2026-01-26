"""
Security utilities for authentication and authorization
"""

import hashlib
import logging
import os
import secrets
from datetime import datetime
from typing import Optional

from jose import JWTError, jwt

logger = logging.getLogger(__name__)

def generate_secure_token(length: int = 32) -> str:
    """Generate a cryptographically secure random token"""
    return secrets.token_urlsafe(length)

def hash_password(password: str) -> str:
    """Hash password using SHA-256 with salt"""
    salt = secrets.token_hex(16)
    password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    return f"{salt}:{password_hash}"

def verify_password(password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    try:
        salt, password_hash = hashed_password.split(":")
        return hashlib.sha256((password + salt).encode()).hexdigest() == password_hash
    except Exception:
        return False

def validate_token(token: str, secret_key: str) -> Optional[dict]:
    """Validate JWT token and return payload"""
    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=["HS256"],
            options={"verify_exp": True}
        )
        return payload
    except JWTError as e:
        logger.warning(f"Token validation failed: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error during token validation: {e}")
        return None

def sanitize_input(input_string: str) -> str:
    """Sanitize user input to prevent injection attacks"""
    if not input_string:
        return ""
    
    # Remove potentially dangerous characters
    dangerous_chars = ["<", ">", "&", "\"", "'", "/", "\\", ";", ":", "(", ")", "{", "}"]
    sanitized = input_string
    
    for char in dangerous_chars:
        sanitized = sanitized.replace(char, "")
    
    return sanitized.strip()

def validate_email(email: str) -> bool:
    """Validate email format"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_api_key_format(api_key: str, provider: str) -> bool:
    """Validate API key format based on provider"""
    if not api_key or len(api_key) < 10:
        return False
    
    if provider.lower() == "openai":
        return api_key.startswith("sk-") and len(api_key) >= 20
    elif provider.lower() == "anthropic":
        return api_key.startswith("sk-ant-") and len(api_key) >= 20
    
    # Generic validation for other providers
    return len(api_key) >= 10

def rate_limit_key(identifier: str) -> str:
    """Generate rate limit key for cache"""
    timestamp = datetime.utcnow().strftime("%Y%m%d%H")
    return f"rate_limit:{identifier}:{timestamp}"

def is_safe_url(url: str) -> bool:
    """Check if URL is safe for redirects"""
    if not url:
        return False
    
    # Allow only relative URLs or same-origin URLs
    if url.startswith("/") and not url.startswith("//"):
        return True
    
    # Add your domain validation here
    allowed_domains = os.getenv("ALLOWED_DOMAINS", "").split(",")
    for domain in allowed_domains:
        if url.startswith(f"https://{domain}") or url.startswith(f"http://{domain}"):
            return True
    
    return False

def get_client_ip(request) -> str:
    """Get client IP address from request"""
    # Check for forwarded headers first
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    
    return request.client.host if request.client else "unknown"
