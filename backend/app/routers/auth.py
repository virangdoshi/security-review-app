"""Authentication router.

JWT is issued on login and stored in an HttpOnly cookie for browser clients.
Bearer Authorization remains supported for tests and programmatic clients.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import PyJWTError
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.config import get_settings, is_production_like
from app.database import UserTable, get_db
from app.models import Token, User
from app.rate_limit import limiter
from app.services import user_service

logger = logging.getLogger(__name__)

router = APIRouter()

_settings = get_settings()
SECRET_KEY = _settings.secret_key
if not SECRET_KEY:
    raise ValueError("SECRET_KEY environment variable must be set")
if len(SECRET_KEY) < 32:
    raise ValueError(
        "SECRET_KEY must be at least 32 characters; generate one with "
        "`python -c \"import secrets; print(secrets.token_urlsafe(48))\"`"
    )

ALGORITHM = _settings.algorithm
ACCESS_TOKEN_EXPIRE_MINUTES = _settings.access_token_expire_minutes
ACCESS_COOKIE_NAME = _settings.access_cookie_name
REFRESH_COOKIE_NAME = _settings.refresh_cookie_name
REFRESH_TOKEN_EXPIRE_DAYS = _settings.refresh_token_expire_days
JWT_ISSUER = _settings.jwt_issuer
JWT_AUDIENCE = _settings.jwt_audience
ALLOW_SELF_REGISTRATION = _settings.allow_self_registration


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=1, max_length=320)
    password: str = Field(..., min_length=1, max_length=512)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=12, max_length=512)
    name: Optional[str] = Field(default=None, max_length=255)


class LoginResponse(BaseModel):
    """Browser login response — token lives in HttpOnly cookie; body is user profile."""

    user: User
    token_type: str = "cookie"
    expires_in: int


def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
    *,
    token_version: int = 0,
) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update(
        {
            "exp": expire,
            "iat": datetime.utcnow(),
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "tv": int(token_version),
        }
    )
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def _decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
        )
    except PyJWTError:
        return None


def _to_pydantic_user(row: UserTable) -> User:
    return User(
        id=row.id,
        email=row.email,
        name=row.name,
        role=row.role,
        created_at=row.created_at or datetime.utcnow(),
        last_login=row.last_login,
        is_superuser=bool(getattr(row, "is_superuser", False)),
    )


def _cookie_secure(request: Request) -> bool:
    if is_production_like():
        return True
    return request.url.scheme == "https"


def _set_access_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=_cookie_secure(request),
        samesite="lax",
        path="/",
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def _clear_access_cookie(response: Response, request: Request) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value="",
        httponly=True,
        secure=_cookie_secure(request),
        samesite="lax",
        path="/",
        max_age=0,
    )


def _set_refresh_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=_cookie_secure(request),
        samesite="lax",
        path="/",
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )


def _clear_refresh_cookie(response: Response, request: Request) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value="",
        httponly=True,
        secure=_cookie_secure(request),
        samesite="lax",
        path="/",
        max_age=0,
    )


def _client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return None


def _maybe_issue_refresh(response: Response, request: Request, user_id: str) -> None:
    from app.services.refresh_tokens import mint_refresh_token

    token = mint_refresh_token(user_id)
    if token:
        _set_refresh_cookie(response, request, token)


def _extract_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials],
) -> Optional[str]:
    """Prefer Authorization Bearer (tests/API clients), then HttpOnly cookie."""
    if credentials and credentials.credentials:
        return credentials.credentials
    cookie = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie:
        return cookie
    return None


_security_optional = HTTPBearer(auto_error=False)


def _credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_security_optional),
    db: Session = Depends(get_db),
) -> User:
    """Return the authenticated user or raise 401."""
    token = _extract_token(request, credentials)
    if not token:
        raise _credentials_exception()

    payload = _decode_token(token)
    if payload is None:
        raise _credentials_exception()

    user_id = payload.get("sub")
    if not user_id:
        raise _credentials_exception()

    user_row = user_service.get_user_by_id(db, user_id)
    if user_row is None or not user_row.is_active:
        raise _credentials_exception()

    token_tv = int(payload.get("tv", 0) or 0)
    row_tv = int(getattr(user_row, "token_version", 0) or 0)
    if token_tv != row_tv:
        raise _credentials_exception()

    return _to_pydantic_user(user_row)


async def get_current_user_optional(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_security_optional),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Return the authenticated user if a valid token is present, else None."""
    try:
        return await get_current_user(request, credentials, db)
    except HTTPException:
        return None


async def require_superuser(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Dependency for routes that require superuser privileges."""
    row = user_service.get_user_by_id(db, current_user.id)
    if row is None or not row.is_active or not row.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superuser privileges required.",
        )
    return current_user


def require_role(*roles: str):
    """Dependency factory: superuser or any of the given roles."""

    async def _dep(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        row = user_service.get_user_by_id(db, current_user.id)
        if row is None or not row.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient privileges.",
            )
        if row.is_superuser or (row.role or "") in roles:
            return current_user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient privileges.",
        )

    return _dep


def _issue_token_for_user(user: UserTable) -> str:
    return create_access_token(
        data={"sub": user.id, "email": user.email, "role": user.role},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        token_version=int(getattr(user, "token_version", 0) or 0),
    )


@router.post("/login", response_model=LoginResponse)
@limiter.limit("10/minute")
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """Authenticate and set HttpOnly JWT cookie."""
    from app.services.audit_service import record_audit

    user = user_service.authenticate_user(
        db, email=payload.email, password=payload.password
    )
    if user is None:
        try:
            from app.prometheus_metrics import record_login

            record_login(False)
        except Exception:
            pass
        record_audit(
            db,
            action="auth.login_failed",
            detail={"email": payload.email[:80]},
            ip=_client_ip(request),
        )
        logger.info("Failed login attempt for email=%s", payload.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        from app.prometheus_metrics import record_login

        record_login(True)
    except Exception:
        pass
    access_token = _issue_token_for_user(user)
    _set_access_cookie(response, request, access_token)
    _maybe_issue_refresh(response, request, user.id)
    record_audit(
        db,
        action="auth.login",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        ip=_client_ip(request),
    )
    return LoginResponse(
        user=_to_pydantic_user(user),
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/login/token", response_model=Token)
@limiter.limit("10/minute")
async def login_token(
    request: Request,
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> Token:
    """Programmatic login that returns a bearer token (tests / API clients)."""
    from app.services.audit_service import record_audit

    user = user_service.authenticate_user(
        db, email=payload.email, password=payload.password
    )
    if user is None:
        record_audit(
            db,
            action="auth.login_failed",
            detail={"email": payload.email[:80], "via": "token"},
            ip=_client_ip(request),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = _issue_token_for_user(user)
    record_audit(
        db,
        action="auth.login",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        detail={"via": "token"},
        ip=_client_ip(request),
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
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Registration failed.",
        )
    except (user_service.InvalidPasswordError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return _to_pydantic_user(user)


@router.get("/me", response_model=User)
async def get_current_user_info(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.post("/refresh", response_model=LoginResponse)
@limiter.limit("30/minute")
async def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """Exchange a Redis refresh cookie for a new access token (when enabled)."""
    from app.services.audit_service import record_audit
    from app.services.refresh_tokens import resolve_refresh_token, rotate_refresh_token

    if not get_settings().enable_refresh_tokens:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refresh tokens are disabled.",
        )

    raw = request.cookies.get(REFRESH_COOKIE_NAME)
    user_id = resolve_refresh_token(raw or "")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    user_row = user_service.get_user_by_id(db, user_id)
    if user_row is None or not user_row.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    access_token = _issue_token_for_user(user_row)
    new_refresh = rotate_refresh_token(raw or "", user_row.id)
    if not new_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not rotate refresh token. Please sign in again.",
        )
    _set_access_cookie(response, request, access_token)
    _set_refresh_cookie(response, request, new_refresh)
    record_audit(
        db,
        action="auth.refresh",
        actor_user_id=user_row.id,
        resource_type="user",
        resource_id=user_row.id,
        ip=_client_ip(request),
    )
    return LoginResponse(
        user=_to_pydantic_user(user_row),
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Clear the HttpOnly access cookie (and refresh cookie if present)."""
    from app.services.audit_service import record_audit
    from app.services.refresh_tokens import revoke_refresh_token

    raw = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw:
        revoke_refresh_token(raw)
    _clear_access_cookie(response, request)
    _clear_refresh_cookie(response, request)
    record_audit(
        db,
        action="auth.logout",
        actor_user_id=current_user.id,
        resource_type="user",
        resource_id=current_user.id,
        ip=_client_ip(request),
    )
    return {"message": "Successfully logged out"}
