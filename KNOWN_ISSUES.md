# Known Issues — IndianOptionsIntelligence

Tracked limitations and environmental constraints. Update as issues are fixed or new ones appear.

---

## KI-001 — Docker / Postgres / Redis unavailable via apt on agent VM

| | |
| --- | --- |
| **Severity** | High (for agent verification) |
| **Environment** | Cursor Cloud agent (Ubuntu) |
| **Symptom** | `apt` cannot reach Ubuntu archives; Docker Engine, PostgreSQL, and Redis packages cannot be installed through apt. |
| **Impact** | Full Docker Compose stack cannot be brought up on the agent VM. |
| **Workaround** | Milestone 1 verification uses **SQLite** plus **database-backed sessions** when Compose is unavailable. Windows developers use Docker Desktop + Compose as the primary path. |
| **Status** | Open — environmental; not an application bug |

See `docs/SETUP_REPORT.md` and [DEPLOYMENT.md](./DEPLOYMENT.md) §6.

---

## KI-002 — Dual database dialect differences

| | |
| --- | --- |
| **Severity** | Medium |
| **Symptom** | PostgreSQL `JSONB` / some constraint features differ on SQLite. |
| **Impact** | Migrations or raw SQL written only for Postgres may fail on agent SQLite. |
| **Workaround** | Prefer portable SQLAlchemy types; use JSON on SQLite; keep M1 schema simple. |
| **Status** | Open — accepted trade-off (ADR-004) |

---

## KI-003 — Next.js security advisories (upgrade note)

| | |
| --- | --- |
| **Severity** | Medium (supply chain) |
| **Context** | Next.js has published CVEs affecting certain 15.x lines (e.g. authorization bypass / cache-related issues in older patches). |
| **Current pin** | Frontend depends on `next` **^15.5.7** (see `frontend/package.json`), which is intended to sit on a patched 15.x release line. |
| **Action** | After `npm ci` / lockfile updates, re-check [Next.js security advisories](https://github.com/vercel/next.js/security) and `npm audit`. Do not downgrade below the patched minor without review. |
| **Status** | Monitor — verify lockfile resolves to ≥15.5.7 (or newer patched) on each dependency bump |

---

## KI-004 — Default admin credentials are public in docs

| | |
| --- | --- |
| **Severity** | Low (local) / Critical if used in shared hosting |
| **Symptom** | Documented seed `admin@localhost.local` / `ChangeMeAdmin!234`. |
| **Impact** | Anyone with docs knowledge can log in if the seed is left unchanged on a reachable host. |
| **Workaround** | Change password immediately on non-private machines; disable seed when `ENVIRONMENT=production`. |
| **Status** | Accepted for local DX — enforce in seed script |

---

## KI-005 — Provider stubs return not-configured

| | |
| --- | --- |
| **Severity** | Info |
| **Symptom** | Market/option/broker endpoints report stubs or HTTP 501. |
| **Impact** | Expected in Milestone 1; not a defect. |
| **Status** | By design until M2+ adapters |

---

## KI-006 — Frontend still on create-next-app template

| | |
| --- | --- |
| **Severity** | Low |
| **Symptom** | `frontend/src/app/page.tsx` may still show the default Next.js starter until dashboard UI lands. |
| **Impact** | Cosmetic; auth/dashboard work replaces this in M1. |
| **Status** | Open until M1 frontend shell merges |

---

## Resolved

_None yet._
