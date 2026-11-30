# Security — IndianOptionsIntelligence

**Scope:** Milestone 1 authentication model, session handling, secrets hygiene, and forward-looking controls for market/broker credentials.  
**Not a pentest report** — engineering security baseline for local and early hosted deployments.

---

## 1. Threat model (M1)

| Asset | Risk | Mitigation |
| --- | --- | --- |
| User passwords | Theft via DB leak | bcrypt hashing; never log plaintext |
| JWT access/refresh | XSS theft | httpOnly cookies; no localStorage tokens |
| Admin account | Default credentials on shared hosts | Dev-only seed; force change in non-local |
| Audit trail | Tampering | Append-only inserts; no update API |
| Provider API keys (future) | Leak via git/logs | Env/secret store; redacted logs |
| Live trading (future) | Unintended orders | Module disabled; dual gates + audit |

Out of scope for M1: DDoS mitigation, WAF, HSM, formal compliance certifications.

---

## 2. Authentication

### 2.1 Password policy

| Rule | M1 baseline |
| --- | --- |
| Minimum length | 12 characters |
| Complexity | Enforce via validation (upper/lower/digit/symbol recommended) |
| Storage | `passlib` bcrypt (or equivalent); unique salt per hash |
| Reset | Not required for M1; add tokenized reset later |

**Default local admin (development seed only):**

- Email: `admin@localhost.local`  
- Password: `ChangeMeAdmin!234`  

Do **not** use this password on any shared, staging, or production deployment. Seed scripts should refuse to create this account when `ENVIRONMENT=production`.

### 2.2 JWT & cookies

| Token | Lifetime (suggested) | Storage |
| --- | --- | --- |
| Access | 15 minutes | httpOnly cookie |
| Refresh | 7–14 days | httpOnly cookie; **hash stored in `sessions`** |

Claims (access): `sub` (user id), `role`, `type=access`, `jti`, `exp`, `iat`.  
Signing: HS256 with `JWT_SECRET` from environment (≥32 random bytes). Prefer asymmetric keys later if services split.

Cookie flags:

| Flag | Local HTTP | Production HTTPS |
| --- | --- | --- |
| HttpOnly | yes | yes |
| Secure | no | **yes** |
| SameSite | Lax | Lax or Strict |
| Path | `/` | `/` |

### 2.3 Logout & revocation

- Logout sets `sessions.revoked_at` and clears cookies.  
- Admin can revoke all sessions for a user.  
- Refresh rotation: issue new refresh token; invalidate previous hash (detect reuse → revoke family).

### 2.4 Roles

| Role | Capabilities (M1) |
| --- | --- |
| `user` | Own profile, preferences, dashboard shell |
| `admin` | User management, audit query, system summary |

Role checks occur in FastAPI dependencies—not only in the UI.

---

## 3. Authorization & session fixation

- Bind session metadata (`user_agent`, `ip_address`) for forensics; optional soft mismatch alerts later.  
- Regenerate session on login.  
- Disable inactive users (`is_active=false`) → reject auth dependencies.

---

## 4. Audit logging

Security-relevant events **must** be written to `audit_logs`:

- `auth.register`  
- `auth.login.success` / `auth.login.failure`  
- `auth.logout`  
- `auth.refresh` / `auth.refresh.reuse_detected`  
- `admin.user.update` / `admin.session.revoke`  
- `preferences.update`  

**Forbidden in audit `meta`:** passwords, raw tokens, Authorization headers, full cookie headers.

---

## 5. API & transport

| Control | Practice |
| --- | --- |
| CORS | Explicit origins (`http://localhost:3847`); no `*` with credentials |
| HTTPS | Required outside local Docker |
| Rate limiting | Recommended on `/auth/login` and `/auth/register` (M1 optional; track in roadmap) |
| Input validation | Pydantic v2 models on all bodies |
| Error messages | Generic auth failures (“Invalid credentials”) |

---

## 6. Secrets management

| Secret | Location |
| --- | --- |
| `JWT_SECRET` | Environment / Compose secrets |
| `DATABASE_URL` | Environment |
| `REDIS_URL` | Environment |
| Broker / market API keys | Future: env or secret manager; **never commit** |

`.env` is gitignored. Provide `.env.example` with placeholders only.

---

## 7. Dependency & supply chain

- Pin or lock backend dependencies (`requirements.txt` / `uv.lock` / poetry lock).  
- Frontend uses `package-lock.json`.  
- Track Next.js security advisories; keep on patched 15.x (see [KNOWN_ISSUES.md](./KNOWN_ISSUES.md)).  
- Run `npm audit` / `pip audit` in CI when workflows are added.

---

## 8. Future: broker credentials & execution

1. Store API secrets encrypted at rest (application key from KMS/env).  
2. Separate **read-only market** credentials from **trading** credentials.  
3. Live execution requires explicit feature flag + admin approval + risk kill switch.  
4. Paper trading must not reuse live order endpoints accidentally—separate service interfaces.

---

## 9. Local development hygiene

- Change the seeded admin password after first login on shared machines.  
- Do not expose ports 8847/3847 to the public internet without TLS and hardened secrets.  
- SQLite `dev.db` may contain password hashes—treat as sensitive; already gitignored patterns cover `*.db`.

---

## 10. Incident response (lightweight)

1. Revoke all sessions (`sessions.revoked_at`).  
2. Rotate `JWT_SECRET` (forces re-login).  
3. Force password reset for affected users (when reset flow exists).  
4. Preserve `audit_logs` for investigation.

See [API_DOCUMENTATION.md](./API_DOCUMENTATION.md) for auth routes and [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md) for session/audit tables.
