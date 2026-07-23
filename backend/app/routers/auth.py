"""Authentication router.

This module exposes the real, DB-backed authentication primitives used by the
rest of the API. Password hashing lives in ``services.user_service``; this
file concerns itself only with request/response shapes, JWT issuance, and
FastAPI dependencies.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.database import UserTable, get_db
from app.models import Token, User
from app.rate_limit import limiter
from app.services import user_service

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# JWT config — loaded at import time so misconfiguration fails loudly rather
# than silently issuing unsigned tokens.
# ---------------------------------------------------------------------------

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("SECRET_KEY environment variable must be set")
if len(SECRET_KEY) < 32:
    raise ValueError(
        "SECRET_KEY must be at least 32 characters; generate one with "
        "`python -c \"import secrets; print(secrets.token_urlsafe(48))\"`"
    )

ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# Self-registration is off by default. Operators opt in for pilots / demos by
# setting ALLOW_SELF_REGISTRATION=true; in any other environment, accounts are
# provisioned via the admin bootstrap script or a future admin UI.
ALLOW_SELF_REGISTRATION = os.getenv("ALLOW_SELF_REGISTRATION", "false").lower() in (
    "1",
    "true",
    "yes",
)


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------


class LoginRequest(BaseModel):
    # Plain str so local-dev bootstrap can use identifier ``admin`` (not an email).
    email: str = Field(..., min_length=1, max_length=320)
    password: str = Field(..., min_length=1, max_length=512)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=12, max_length=512)
    name: Optional[str] = Field(default=None, max_length=255)


# ---------------------------------------------------------------------------
# Token helpers
# ---------------------------------------------------------------------------


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def _decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None


def _to_pydantic_user(row: UserTable) -> User:
    return User(
        id=row.id,
        email=row.email,
        name=row.name,
        role=row.role,
        created_at=row.created_at or datetime.utcnow(),
        last_login=row.last_login,
    )


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------

_security = HTTPBearer(auto_error=True)
_security_optional = HTTPBearer(auto_error=False)


def _credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_security),
    db: Session = Depends(get_db),
) -> User:
    """Return the authenticated user or raise 401.

    Unlike the previous implementation, this fetches the user row from the
    database — a valid JWT with an unknown ``sub`` is no longer sufficient.
    """
    payload = _decode_token(credentials.credentials)
    if payload is None:
        raise _credentials_exception()

    user_id = payload.get("sub")
    if not user_id:
        raise _credentials_exception()

    user_row = user_service.get_user_by_id(db, user_id)
    if user_row is None or not user_row.is_active:
        raise _credentials_exception()

    return _to_pydantic_user(user_row)


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_security_optional),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Return the authenticated user if a valid token is present, else None."""
    if credentials is None:
        return None
    payload = _decode_token(credentials.credentials)
    if payload is None:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    user_row = user_service.get_user_by_id(db, user_id)
    if user_row is None or not user_row.is_active:
        return None
    return _to_pydantic_user(user_row)


async def require_superuser(current_user: User = Depends(get_current_user)) -> User:
    """Dependency for routes that require superuser privileges."""
    # The pydantic User model does not currently expose is_superuser; look it
    # up again so we always authorise against a fresh row rather than a role
    # string baked into the token.
    # (A small extra query — acceptable for admin-only routes.)
    from app.database import SessionLocal

    with SessionLocal() as db:
        row = user_service.get_user_by_id(db, current_user.id)
        if row is None or not row.is_active or not row.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Superuser privileges required.",
            )
    return current_user


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("/login", response_model=Token)
@limiter.limit("10/minute")
async def login(
    request: Request,
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> Token:
    """Authenticate via email + password and return a bearer token."""
    user = user_service.authenticate_user(
        db, email=payload.email, password=payload.password
    )
    if user is None:
        # Generic error message — do not disclose whether the email exists.
        logger.info("Failed login attempt for email=%s", payload.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    expires_delta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.id, "email": user.email, "role": user.role},
        expires_delta=expires_delta,
    )
    return Token(
        access_token=access_token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/register", response_model=User, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(
    request: Request,
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> User:
    """Self-service registration; gated by ALLOW_SELF_REGISTRATION."""
    if not ALLOW_SELF_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Self-registration is disabled. Contact an administrator.",
        )
    try:
        user = user_service.create_user(
            db,
            email=payload.email,
            password=payload.password,
            name=payload.name,
        )
    except user_service.DuplicateEmailError:
        # Do not disclose which emails are registered.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Registration failed.",
        )
    except (user_service.InvalidPasswordError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return _to_pydantic_user(user)


@router.get("/me", response_model=User)
async def get_current_user_info(current_user: User = Depends(get_current_user)) -> User:
    """Return the currently authenticated user's profile."""
    return current_user


@router.post("/logout")
async def logout(current_user: User = Depends(get_current_user)) -> dict:
    """Placeholder logout.

    JWTs are stateless; there is no server-side session to invalidate here.
    Clients should discard the token. A future phase may add a token
    revocation table keyed on ``jti``.
    """
    return {"message": "Successfully logged out"}
