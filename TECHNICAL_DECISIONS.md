# Technical Decisions — IndianOptionsIntelligence

Architecture Decision Records (ADRs) in lightweight form. Decisions are binding for Milestone 1 unless superseded by a newer entry.

---

## ADR-001 — Modular monolith (not microservices)

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Early product needs clear module boundaries without ops overhead of many services. |
| **Decision** | Single FastAPI deployable with `backend/app/modules/*` packages; in-process calls. |
| **Consequences** | Simpler local Compose; shared DB transactions; extract services later only if needed. |

---

## ADR-002 — FastAPI + SQLAlchemy 2 + Pydantic v2 + Alembic

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Need typed API models, async-friendly Python stack, and migrations. |
| **Decision** | FastAPI for HTTP; SQLAlchemy 2 mapped style; Pydantic v2 for schemas/settings; Alembic for Postgres migrations. |
| **Consequences** | Strong OpenAPI; team must follow SQLAlchemy 2 query patterns (`select()`, not legacy `Query`). |

---

## ADR-003 — Next.js 15 App Router frontend

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Dashboard + auth UI with TypeScript and Tailwind. |
| **Decision** | Next.js 15 (React 19) on port **3847**; talk to API on **8847** with cookie credentials. |
| **Consequences** | Keep Next on patched releases (security); avoid storing JWTs in JS-accessible storage. |

---

## ADR-004 — PostgreSQL + Redis via Docker Compose; SQLite fallback

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Windows Docker Desktop is the primary local stack. Agent VMs may lack Docker when `apt` cannot reach Ubuntu archives. |
| **Decision** | Compose runs Postgres 16 + Redis 7. When Compose is unavailable, use SQLite and **database-backed sessions** (Redis optional). |
| **Consequences** | Models must stay reasonably dialect-portable; JSONB → JSON on SQLite; document dual paths in DEPLOYMENT.md. |

---

## ADR-005 — JWT access + refresh in httpOnly cookies

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | XSS should not trivially steal bearer tokens from localStorage. |
| **Decision** | Issue access + refresh JWTs as httpOnly cookies; persist refresh token **hashes** in `sessions`. |
| **Consequences** | Frontend must use `credentials: 'include'`; CORS must allow specific origins with credentials. |

---

## ADR-006 — Roles: `admin` and `user` only (M1)

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | M1 needs authorization without a full RBAC matrix. |
| **Decision** | Two roles in `roles` table; enforce in FastAPI dependencies. |
| **Consequences** | Finer permissions deferred; avoid hard-coding role checks only in React. |

---

## ADR-007 — Provider-independent market/broker Protocols

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Indian brokers and data vendors differ; strategy code must not couple to one SDK. |
| **Decision** | Define `MarketDataProvider`, `OptionChainProvider`, `HistoricalDataProvider`, `InstrumentMasterProvider` (and separate broker order Protocol later). M1 ships stubs only—**no invented vendor endpoints**. |
| **Consequences** | First real adapter requires vendor docs and secrets; stubs return 501/not configured. |

---

## ADR-008 — Focus underlyings: NIFTY, BANKNIFTY, SENSEX

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Index options are the product wedge. |
| **Decision** | First-class codes `NIFTY`, `BANKNIFTY`, `SENSEX` across preferences, instruments, and APIs. |
| **Consequences** | Equity/commodity expansion is additive via instrument master, not a M1 requirement. |

---

## ADR-009 — Paper trading before live execution

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Live orders carry financial and compliance risk. |
| **Decision** | Paper trading is a future milestone; live execution is a gated later module (19). Neither ships in M1. |
| **Consequences** | No order placement code paths in M1; risk module must precede live enablement. |

---

## ADR-010 — Windows PowerShell DX scripts

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Target developers use Windows + Cursor Pro. |
| **Decision** | Ship `scripts/setup-dev.ps1`, `start-dev.ps1`, `stop-dev.ps1`, `health-check.ps1` wrapping Compose and health probes. |
| **Consequences** | Linux agents use Compose CLI / manual uvicorn+npm; document both. |

---

## ADR-011 — Default local admin seed

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Need a predictable local login for smoke tests. |
| **Decision** | Seed `admin@localhost.local` / `ChangeMeAdmin!234` in development only. |
| **Consequences** | Production seed must refuse or require override; document in SECURITY.md. |

---

## ADR-012 — Audit logging as a first-class M1 module

| | |
| --- | --- |
| **Status** | Accepted |
| **Context** | Auth and admin actions need forensic trail early. |
| **Decision** | Append-only `audit_logs`; wire auth/admin/preferences events in M1. |
| **Consequences** | Slight write overhead; never put secrets in `meta`. |

---

## Superseding decisions

When replacing an ADR, add a new numbered entry with `Status: Accepted` and mark the old one `Superseded by ADR-XXX`. Do not delete history.
