# API Documentation — IndianOptionsIntelligence

**Base URL (local):** `http://localhost:8847`  
**API prefix:** `/api/v1`  
**OpenAPI:** `GET /docs` (Swagger UI), `GET /redoc`, `GET /openapi.json`  
**Auth:** JWT access + refresh tokens delivered as **httpOnly cookies** (not localStorage)

Frontend origin: `http://localhost:3847` (CORS allowlisted).

---

## 1. Conventions

| Topic | Rule |
| --- | --- |
| Content type | `application/json` |
| Errors | `{ "detail": "..." }` or validation error array (FastAPI default) |
| Auth cookies | `access_token`, `refresh_token` (names configurable via settings) |
| CSRF | SameSite=`lax` for local; document `strict` for production HTTPS |
| Versioning | URL path `/api/v1` |
| Time | ISO-8601 UTC in JSON |

### Cookie attributes (dev)

| Attribute | Value |
| --- | --- |
| HttpOnly | `true` |
| Secure | `false` on localhost HTTP; `true` behind HTTPS |
| SameSite | `Lax` |
| Path | `/` |

---

## 2. Health

### `GET /health`

Liveness probe — no auth.

**200 response**

```json
{
  "status": "ok",
  "service": "indian-options-intelligence",
  "version": "0.1.0"
}
```

### `GET /api/v1/health/ready`

Readiness: checks database (and Redis when configured).

**200**

```json
{
  "status": "ready",
  "database": "ok",
  "redis": "ok"
}
```

**503** when database unreachable. If Redis is optional (agent SQLite mode), `redis` may be `"skipped"` while overall status remains `ready`.

---

## 3. Auth — Milestone 1

### `POST /api/v1/auth/register`

Create a user with role `user`.

**Body**

```json
{
  "email": "trader@example.com",
  "password": "Str0ngPass!word",
  "full_name": "Example Trader"
}
```

**201** — user profile; sets auth cookies on success (or require explicit login—implementation should pick one and document in OpenAPI).

**400/409** — validation or email already registered.

### `POST /api/v1/auth/login`

**Body**

```json
{
  "email": "admin@example.com",
  "password": "ChangeMeAdmin!234"
}
```

**200** — profile JSON + `Set-Cookie` for access and refresh tokens; creates `sessions` row; writes `auth.login.success` audit event.

**401** — invalid credentials (`auth.login.failure` audited without revealing which field failed).

### `POST /api/v1/auth/logout`

Requires valid session (access or refresh).

**204** — revokes refresh session; clears cookies; audit `auth.logout`.

### `POST /api/v1/auth/refresh`

Uses refresh cookie; rotates refresh token hash; issues new access cookie.

**200** — `{ "ok": true }` or refreshed profile summary.

**401** — missing/expired/revoked refresh.

### `GET /api/v1/auth/me`

Requires access cookie.

**200**

```json
{
  "id": "uuid",
  "email": "admin@example.com",
  "full_name": "Local Admin",
  "role": "admin",
  "is_active": true
}
```

---

## 4. Users & preferences — Milestone 1

### `GET /api/v1/users/me/preferences`

Authenticated. Returns `user_preferences` for current user (creates defaults if missing).

### `PATCH /api/v1/users/me/preferences`

**Body** (partial)

```json
{
  "timezone": "Asia/Kolkata",
  "theme": "dark",
  "default_underlying": "NIFTY",
  "notify_email": false
}
```

**200** — updated preferences; audit `preferences.update`.

---

## 5. Admin — Milestone 1 shell

All routes require role `admin`.

### `GET /api/v1/admin/users`

Paginated user list: `?skip=0&limit=50`.

### `PATCH /api/v1/admin/users/{user_id}`

Activate/deactivate or change role (`user` / `admin`).

### `POST /api/v1/admin/users/{user_id}/sessions/revoke`

Revoke all refresh sessions for a user.

### `GET /api/v1/admin/audit`

Query audit log: filters `action`, `actor_user_id`, `from`, `to`, pagination.

### `GET /api/v1/admin/system/summary`

Dashboard shell payload: user counts, active sessions, health snippet, provider stub statuses.

---

## 6. Provider stubs — Milestone 1

These endpoints exist so the dashboard and integration tests can discover adapter status. They **do not** call real brokers.

### `GET /api/v1/providers/status`

```json
{
  "market_data": { "configured": false, "provider": null },
  "option_chain": { "configured": false, "provider": null },
  "historical": { "configured": false, "provider": null },
  "instrument_master": { "configured": false, "provider": null },
  "broker": { "configured": false, "provider": null }
}
```

### `GET /api/v1/market/underlyings`

Returns the focus index list as static domain constants:

```json
{
  "underlyings": [
    { "code": "NIFTY", "name": "NIFTY 50" },
    { "code": "BANKNIFTY", "name": "BANK NIFTY" },
    { "code": "SENSEX", "name": "SENSEX" }
  ]
}
```

Quotes, chains, and history endpoints return **501 Not Implemented** or empty stub payloads until a provider is registered (see [MARKET_DATA_INTEGRATIONS.md](./MARKET_DATA_INTEGRATIONS.md)).

---

## 7. Out of scope endpoints (documented for roadmap)

| Area | Example paths | Milestone |
| --- | --- | --- |
| Indicators | `/api/v1/indicators/...` | Future |
| Strategies | `/api/v1/strategies/...` | Future |
| Signals | `/api/v1/signals/...` | Future |
| Paper trading | `/api/v1/paper/...` | Future |
| Live execution | `/api/v1/execution/...` | Gated future — disabled |

Calling unimplemented routers should yield **404** (not mounted) or **501**.

---

## 8. Error codes (application-level)

| HTTP | When |
| --- | --- |
| 400 | Malformed body / business validation |
| 401 | Missing or invalid auth |
| 403 | Authenticated but insufficient role |
| 404 | Unknown resource |
| 409 | Conflict (duplicate email) |
| 429 | Rate limit (optional M1; planned hardening) |
| 501 | Provider / feature not implemented |
| 503 | Dependency unavailable (DB) |

---

## 9. TradingView temporary check

Default Setup 1 `mode` is `tradingview`. No scraping.

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/api/v1/tradingview/symbols` | no | Supported symbols + notes |
| GET | `/api/v1/tradingview/snapshots` | yes | Latest stored snapshots |
| POST | `/api/v1/tradingview/snapshots` | yes | Manual last-price snapshot from chart |
| POST | `/api/v1/tradingview/webhook` | optional `X-IOI-Token` | TradingView alert intake |
| GET/POST | `/api/v1/setup1/overview` / `evaluate?mode=tradingview` | yes | Regime/call evaluation from snapshot |

Webhook body example: `{ "instrument": "NIFTY", "symbol": "NSE:NIFTY", "last_price": 24150.25, "exchange_ts": "..." }`.  
TradingView cloud webhooks require public HTTPS on ports 80/443.

---

## 10. Example: login with curl

```bash
curl -i -c cookies.txt -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"ChangeMeAdmin!234"}' \
  http://localhost:8847/api/v1/auth/login

curl -b cookies.txt http://localhost:8847/api/v1/auth/me
```

See [SECURITY.md](./SECURITY.md) for password policy and cookie hardening, and [DEPLOYMENT.md](./DEPLOYMENT.md) for port mapping.
