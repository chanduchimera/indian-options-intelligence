"""Auth and user API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RoleOut(BaseModel):
    id: UUID
    name: str

    model_config = {"from_attributes": True}


class UserOut(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str | None
    is_active: bool
    role: RoleOut
    created_at: datetime

    model_config = {"from_attributes": True}


class MessageOut(BaseModel):
    message: str


class PreferenceOut(BaseModel):
    theme: str
    default_index: str
    timezone: str
    notify_email: bool

    model_config = {"from_attributes": True}


class PreferenceUpdate(BaseModel):
    theme: str | None = None
    default_index: str | None = None
    timezone: str | None = None
    notify_email: bool | None = None
