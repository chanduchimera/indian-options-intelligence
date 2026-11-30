# Database Schema — IndianOptionsIntelligence

**ORM:** SQLAlchemy 2.x (mapped declarative)  
**Migrations:** Alembic  
**Primary engine:** PostgreSQL 16  
**Fallback (agent / no Compose):** SQLite file (e.g. `backend/dev.db`) with DB-backed sessions when Redis is unavailable

Milestone 1 persists **identity, authorization, sessions, preferences, and audit**. Market/strategy tables are reserved for later milestones and may appear as empty models or deferred migrations.

---

## 1. Conventions

| Rule | Detail |
| --- | --- |
| Primary keys | UUID (`uuid4`) as string/UUID column, unless noted |
| Timestamps | `created_at`, `updated_at` in UTC (`timezone=True` on Postgres) |
| Soft delete | Not used in M1; prefer deactivate flags where needed (`is_active`) |
| Naming | `snake_case` tables and columns |
| Money / prices | Deferred; use `Numeric` when market tables arrive |
| Indexes | Unique constraints on natural keys (email, session token hash) |

---

## 2. Entity-relationship (Milestone 1)

```
roles 1───* users *───1 roles          (users.role_id → roles.id)
users 1───* sessions
users 1───1 user_preferences
users 1───* audit_logs                 (nullable actor for system events)
```

---

## 3. Tables — Milestone 1

### 3.1 `roles`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | UUID PK | |
| `name` | VARCHAR(32) UNIQUE | `admin`, `user` |
| `description` | VARCHAR(255) NULL | |
| `created_at` | TIMESTAMPTZ | |

**Seed:** `admin`, `user`.

### 3.2 `users`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | UUID PK | |
| `email` | VARCHAR(320) UNIQUE NOT NULL | Lowercased on write |
| `hashed_password` | VARCHAR(255) NOT NULL | bcrypt / passlib |
| `full_name` | VARCHAR(120) NULL | |
| `role_id` | UUID FK → `roles.id` NOT NULL | |
| `is_active` | BOOLEAN NOT NULL DEFAULT TRUE | |
| `created_at` | TIMESTAMPTZ | |
| `updated_at` | TIMESTAMPTZ | |

**Default local admin (dev seed only):**  
`admin@localhost.local` / `ChangeMeAdmin!234` — must be changed outside local sandbox.

### 3.3 `sessions`

Stores refresh-token sessions (and optionally access jti denylist hooks).

| Column | Type | Notes |
| --- | --- | --- |
| `id` | UUID PK | |
| `user_id` | UUID FK → `users.id` ON DELETE CASCADE | |
| `refresh_token_hash` | VARCHAR(128) UNIQUE NOT NULL | SHA-256 of refresh token |
| `user_agent` | VARCHAR(512) NULL | |
| `ip_address` | VARCHAR(64) NULL | |
| `expires_at` | TIMESTAMPTZ NOT NULL | |
| `revoked_at` | TIMESTAMPTZ NULL | Set on logout / admin revoke |
| `created_at` | TIMESTAMPTZ | |

**Indexes:** `(user_id)`, `(expires_at)`, unique `(refresh_token_hash)`.

When Redis is available, short-lived access-token metadata may also be cached; **session authority remains the DB row** so SQLite-only agent runs still work.

### 3.4 `user_preferences`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | UUID PK | |
| `user_id` | UUID FK → `users.id` UNIQUE | One row per user |
| `timezone` | VARCHAR(64) DEFAULT `Asia/Kolkata` | |
| `theme` | VARCHAR(32) DEFAULT `system` | `light` / `dark` / `system` |
| `notify_email` | BOOLEAN DEFAULT FALSE | Reserved for Notifications module |
| `default_underlying` | VARCHAR(32) NULL | e.g. `NIFTY`, `BANKNIFTY`, `SENSEX` |
| `extra` | JSONB / JSON | Forward-compatible bag |
| `updated_at` | TIMESTAMPTZ | |

SQLite uses `JSON` instead of `JSONB`.

### 3.5 `audit_logs`

Append-only security/domain events.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | UUID PK | |
| `actor_user_id` | UUID FK → `users.id` NULL | Null for anonymous / system |
| `action` | VARCHAR(64) NOT NULL | e.g. `auth.login.success` |
| `resource_type` | VARCHAR(64) NULL | `user`, `session`, … |
| `resource_id` | VARCHAR(64) NULL | |
| `ip_address` | VARCHAR(64) NULL | |
| `user_agent` | VARCHAR(512) NULL | |
| `meta` | JSONB / JSON | Non-sensitive context only |
| `created_at` | TIMESTAMPTZ | |

**Indexes:** `(actor_user_id, created_at DESC)`, `(action, created_at DESC)`.

**Never store passwords, raw JWTs, or full refresh tokens in `meta`.**

---

## 4. Reserved / future tables (not required for M1)

These names are reserved for later Alembic revisions. Do not invent broker-specific columns here.

| Table | Purpose |
| --- | --- |
| `instruments` | Underlyings, derivatives, lot/tick metadata |
| `instrument_expiries` | Expiry calendar per underlying |
| `market_bars` | OHLCV history |
| `option_chain_snapshots` | Chain snapshots keyed by underlying + ts |
| `provider_credentials` | Encrypted vendor keys (vault pattern) |
| `strategies` | Strategy definitions |
| `signals` | Emitted signals |
| `paper_accounts` | Virtual balances |
| `paper_orders` / `paper_fills` | Simulated execution |
| `risk_limits` | Per-user / global caps |
| `notifications` | Outbox / delivery status |
| `backtest_runs` / `backtest_trades` | Replay results |

---

## 5. Focus underlyings (domain constants)

Instrument codes used across schemas and preferences:

| Code | Exchange context | Notes |
| --- | --- | --- |
| `NIFTY` | NSE index | NIFTY 50 |
| `BANKNIFTY` | NSE index | BANK NIFTY |
| `SENSEX` | BSE index | SENSEX |

Exact exchange tokens come from `InstrumentMasterProvider` implementations—not hardcoded vendor IDs in M1.

---

## 6. Migrations & environments

| Environment | Database | Session store | Migration path |
| --- | --- | --- |
| Windows Docker Compose | PostgreSQL 16 | Redis + DB sessions | `alembic upgrade head` |
| Agent VM (no apt Docker) | SQLite | DB sessions only | `create_all` and/or SQLite-compatible Alembic |
| CI | Prefer Postgres service container; SQLite for unit smoke | DB or Redis | As configured in workflow |

Connection URLs (examples):

```text
# Compose
DATABASE_URL=postgresql+asyncpg://ioi:ioi@localhost:5432/indian_options

# Agent fallback
DATABASE_URL=sqlite+aiosqlite:///./dev.db
```

---

## 7. ER notes for implementers

- Delete user → cascade sessions and preferences; retain `audit_logs` with `actor_user_id` set NULL or use `ON DELETE SET NULL`.
- Role rename should be migration-driven; application code keys off stable `name`.
- Prefer hashing refresh tokens at rest; access tokens are short-lived JWTs and are not stored in full.

See [SECURITY.md](./SECURITY.md) for cookie and hashing policy, and [DEPLOYMENT.md](./DEPLOYMENT.md) for Compose volume mounts.
