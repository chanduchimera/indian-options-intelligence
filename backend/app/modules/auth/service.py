"""Authentication and session management."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.models import Role, RoleName, User, UserPreference, UserSession
from app.modules.audit.service import write_audit
from app.schemas.auth import LoginRequest, RegisterRequest


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def set_auth_cookies(response: Response, access: str, refresh: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    response.set_cookie(
        key=settings.access_cookie_name,
        value=access,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 24 * 3600,
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    response.delete_cookie(settings.access_cookie_name, path="/")
    response.delete_cookie(settings.refresh_cookie_name, path="/")


async def ensure_roles(db: AsyncSession) -> dict[RoleName, Role]:
    roles: dict[RoleName, Role] = {}
    for name in RoleName:
        result = await db.execute(select(Role).where(Role.name == name))
        role = result.scalar_one_or_none()
        if role is None:
            role = Role(name=name, description=f"{name.value} role")
            db.add(role)
            await db.flush()
        roles[name] = role
    return roles


async def register_user(db: AsyncSession, payload: RegisterRequest, *, ip: str | None) -> User:
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    roles = await ensure_roles(db)
    user = User(
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role_id=roles[RoleName.user].id,
    )
    db.add(user)
    await db.flush()
    db.add(
        UserPreference(
            user_id=user.id,
            theme="dark",
            default_index="NIFTY",
            timezone="Asia/Kolkata",
        )
    )
    await write_audit(
        db,
        action="user.register",
        actor_user_id=user.id,
        resource="user",
        detail=user.email,
        ip_address=ip,
    )
    await db.commit()
    result = await db.execute(
        select(User).options(selectinload(User.role)).where(User.id == user.id)
    )
    return result.scalar_one()


async def authenticate(db: AsyncSession, payload: LoginRequest) -> User:
    result = await db.execute(
        select(User).options(selectinload(User.role)).where(User.email == payload.email.lower())
    )
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")
    return user


async def issue_session(
    db: AsyncSession,
    user: User,
    response: Response,
    *,
    ip: str | None,
    user_agent: str | None,
) -> User:
    settings = get_settings()
    jti = str(uuid.uuid4())
    access = create_access_token(subject=str(user.id), role=user.role.name.value)
    refresh = create_refresh_token(subject=str(user.id), jti=jti)
    session = UserSession(
        user_id=user.id,
        refresh_jti=jti,
        refresh_token_hash=_hash_token(refresh),
        user_agent=user_agent,
        ip_address=ip,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(session)
    await write_audit(
        db,
        action="user.login",
        actor_user_id=user.id,
        resource="session",
        detail=jti,
        ip_address=ip,
    )
    await db.commit()
    set_auth_cookies(response, access, refresh, settings)
    return user


async def logout(
    db: AsyncSession,
    response: Response,
    *,
    refresh_token: str | None,
    user_id: uuid.UUID | None,
    ip: str | None,
) -> None:
    if refresh_token:
        try:
            payload = decode_token(refresh_token)
            jti = payload.get("jti")
            if jti:
                result = await db.execute(select(UserSession).where(UserSession.refresh_jti == jti))
                session = result.scalar_one_or_none()
                if session and session.revoked_at is None:
                    session.revoked_at = datetime.now(timezone.utc)
        except Exception:  # noqa: BLE001
            pass
    await write_audit(
        db,
        action="user.logout",
        actor_user_id=user_id,
        resource="session",
        ip_address=ip,
    )
    await db.commit()
    clear_auth_cookies(response)


async def refresh_tokens(
    db: AsyncSession,
    response: Response,
    refresh_token: str | None,
    *,
    ip: str | None,
) -> User:
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")
    try:
        payload = decode_token(refresh_token)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    jti = payload.get("jti")
    sub = payload.get("sub")
    if not jti or not sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh payload")

    result = await db.execute(select(UserSession).where(UserSession.refresh_jti == jti))
    session = result.scalar_one_or_none()
    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at < datetime.now(timezone.utc)
        or session.refresh_token_hash != _hash_token(refresh_token)
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session invalid")

    user_result = await db.execute(
        select(User).options(selectinload(User.role)).where(User.id == uuid.UUID(str(sub)))
    )
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")

    # Rotate refresh token
    session.revoked_at = datetime.now(timezone.utc)
    return await issue_session(db, user, response, ip=ip, user_agent=session.user_agent)


async def seed_admin_if_needed(db: AsyncSession) -> None:
    settings = get_settings()
    if not settings.seed_admin_on_startup:
        return
    roles = await ensure_roles(db)
    result = await db.execute(select(User).where(User.email == settings.seed_admin_email.lower()))
    if result.scalar_one_or_none():
        return
    admin = User(
        email=settings.seed_admin_email.lower(),
        hashed_password=hash_password(settings.seed_admin_password),
        full_name="Local Admin",
        role_id=roles[RoleName.admin].id,
    )
    db.add(admin)
    await db.flush()
    db.add(UserPreference(user_id=admin.id))
    await write_audit(db, action="user.seed_admin", actor_user_id=admin.id, resource="user")
    await db.commit()
