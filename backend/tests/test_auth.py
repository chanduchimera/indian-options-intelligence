"""Milestone 1 authentication acceptance tests."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health(client: AsyncClient) -> None:
    r = await client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["database"]["ok"] is True
    assert body["milestone"] == 1


@pytest.mark.asyncio
async def test_register_login_me_logout(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "trader@example.com", "password": "SecurePass123!", "full_name": "Trader One"},
    )
    assert reg.status_code == 201, reg.text
    user = reg.json()
    assert user["email"] == "trader@example.com"
    assert user["role"]["name"] == "user"
    assert "hashed_password" not in user

    # Password must be hashed in DB — verify via failed wrong-password login later

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "trader@example.com", "password": "SecurePass123!"},
    )
    assert login.status_code == 200, login.text
    assert "ioi_access" in login.cookies
    assert "ioi_refresh" in login.cookies

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "trader@example.com"

    prefs = await client.get("/api/v1/users/me/preferences")
    assert prefs.status_code == 200
    assert prefs.json()["default_index"] == "NIFTY"

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 200

    me_after = await client.get("/api/v1/auth/me")
    assert me_after.status_code == 401


@pytest.mark.asyncio
async def test_protected_rejects_anonymous(client: AsyncClient) -> None:
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_admin_role_and_isolation(client: AsyncClient) -> None:
    # Seeded admin
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMeAdmin!234"},
    )
    assert admin_login.status_code == 200, admin_login.text
    assert admin_login.json()["role"]["name"] == "admin"

    users = await client.get("/api/v1/admin/users")
    assert users.status_code == 200
    assert isinstance(users.json(), list)

    await client.post("/api/v1/auth/logout")

    # Standard user cannot list all users
    await client.post(
        "/api/v1/auth/register",
        json={"email": "user2@example.com", "password": "SecurePass123!"},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "user2@example.com", "password": "SecurePass123!"},
    )
    assert login.status_code == 200
    forbidden = await client.get("/api/v1/admin/users")
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_wrong_password(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "hashcheck@example.com", "password": "CorrectHorseBattery"},
    )
    bad = await client.post(
        "/api/v1/auth/login",
        json={"email": "hashcheck@example.com", "password": "wrong-password"},
    )
    assert bad.status_code == 401


@pytest.mark.asyncio
async def test_user_data_isolation_preferences(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "a@example.com", "password": "SecurePass123!"},
    )
    await client.post(
        "/api/v1/auth/login",
        json={"email": "a@example.com", "password": "SecurePass123!"},
    )
    await client.patch(
        "/api/v1/users/me/preferences",
        json={"default_index": "BANKNIFTY"},
    )
    prefs_a = (await client.get("/api/v1/users/me/preferences")).json()
    assert prefs_a["default_index"] == "BANKNIFTY"
    await client.post("/api/v1/auth/logout")

    await client.post(
        "/api/v1/auth/register",
        json={"email": "b@example.com", "password": "SecurePass123!"},
    )
    await client.post(
        "/api/v1/auth/login",
        json={"email": "b@example.com", "password": "SecurePass123!"},
    )
    prefs_b = (await client.get("/api/v1/users/me/preferences")).json()
    assert prefs_b["default_index"] == "NIFTY"
