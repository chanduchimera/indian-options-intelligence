"""Admin-only management routes (Milestone 1: list users)."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DbSession, require_roles
from app.db.models import RoleName, User
from app.schemas.auth import UserOut

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=list[UserOut])
async def list_users(
    db: DbSession,
    _: User = Depends(require_roles(RoleName.admin)),
) -> list[UserOut]:
    result = await db.execute(select(User).options(selectinload(User.role)).order_by(User.created_at))
    users = result.scalars().all()
    return [UserOut.model_validate(u) for u in users]
