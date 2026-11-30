"""Auth HTTP routes."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession
from app.core.security import decode_token
from app.modules.auth import service as auth_service
from app.schemas.auth import LoginRequest, MessageOut, RegisterRequest, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/register", response_model=UserOut, status_code=201)
async def register(payload: RegisterRequest, request: Request, db: DbSession) -> UserOut:
    user = await auth_service.register_user(db, payload, ip=_client_ip(request))
    return UserOut.model_validate(user)


@router.post("/login", response_model=UserOut)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> UserOut:
    user = await auth_service.authenticate(db, payload)
    user = await auth_service.issue_session(
        db,
        user,
        response,
        ip=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return UserOut.model_validate(user)


@router.post("/logout", response_model=MessageOut)
async def logout(
    request: Request,
    response: Response,
    db: DbSession,
    refresh_token: Annotated[str | None, Cookie(alias=get_settings().refresh_cookie_name)] = None,
) -> MessageOut:
    settings = get_settings()
    user_id = None
    access = request.cookies.get(settings.access_cookie_name)
    if access:
        try:
            payload = decode_token(access)
            from uuid import UUID

            user_id = UUID(str(payload["sub"]))
        except Exception:  # noqa: BLE001
            user_id = None
    await auth_service.logout(
        db, response, refresh_token=refresh_token, user_id=user_id, ip=_client_ip(request)
    )
    return MessageOut(message="Logged out")


@router.post("/refresh", response_model=UserOut)
async def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    refresh_token: Annotated[str | None, Cookie(alias=get_settings().refresh_cookie_name)] = None,
) -> UserOut:
    user = await auth_service.refresh_tokens(db, response, refresh_token, ip=_client_ip(request))
    return UserOut.model_validate(user)


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
