"""User profile and preferences routes."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession
from app.db.models import UserPreference
from app.schemas.auth import PreferenceOut, PreferenceUpdate, UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
async def get_profile(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.get("/me/preferences", response_model=PreferenceOut)
async def get_preferences(user: CurrentUser, db: DbSession) -> PreferenceOut:
    result = await db.execute(select(UserPreference).where(UserPreference.user_id == user.id))
    prefs = result.scalar_one_or_none()
    if prefs is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preferences not found")
    return PreferenceOut.model_validate(prefs)


@router.patch("/me/preferences", response_model=PreferenceOut)
async def update_preferences(
    payload: PreferenceUpdate,
    user: CurrentUser,
    db: DbSession,
) -> PreferenceOut:
    result = await db.execute(select(UserPreference).where(UserPreference.user_id == user.id))
    prefs = result.scalar_one_or_none()
    if prefs is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Preferences not found")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(prefs, key, value)
    await db.commit()
    await db.refresh(prefs)
    return PreferenceOut.model_validate(prefs)
