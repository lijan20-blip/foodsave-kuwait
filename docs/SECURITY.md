# Security & privacy configuration

## Implemented
| Control | Where |
|---|---|
| HTTPS + HSTS (production) | Nginx/LB TLS; `Strict-Transport-Security` header added by the API in production |
| Password hashing (scrypt, per-user salt) | `app/security.py` |
| Opaque, hashed, revocable API tokens (30-day TTL); all tokens revoked on password reset | `api_tokens` table |
| RBAC with least privilege | `ROLE_PERMISSIONS` in `app/security.py`; tests in `tests/test_auth_roles.py` |
| OTP: HMAC-hashed codes, 5-min TTL, 5 attempts, 60 s cooldown, 5/hour per number, IP rate limit | `routers/auth.py` |
| Dev OTP never returned in production (startup refuses `OTP_DEV_MODE=true`) | `config.py: Settings.validate` |
| Rate limiting (login, OTP, register, AI) + Nginx `limit_req` | `security.py`, `infrastructure/nginx.conf` |
| SQL injection: ORM parameter binding only | SQLAlchemy |
| XSS: all user data escaped in the web clients (`esc()`); JSON API only; `nosniff`, frame and referrer headers | clients, `main.py` |
| CSRF: bearer tokens in headers (no cookies) → not CSRF-exposed | — |
| Input validation on every endpoint (Pydantic), consistent error envelope | routers |
| Secure uploads: type allow-list, magic-byte check, 5 MB limit, random file names, private storage | `routers/merchant.py` |
| Payments: provider-hosted pages, no card data stored, HMAC-signed webhooks, webhook dedup, idempotent checkout | `services/payments.py`, `services/orders.py` |
| Open-redirect protection on payment return URL | `routers/payments.py` |
| Audit log for logins, admin decisions, listing changes, refunds, recalls, settings | `audit_logs` |
| Account deletion (anonymisation, token revocation) | `DELETE /api/v1/auth/me` |
| Secrets only via environment; `.env.example` provided | — |
| AI: keys server-side only, input length limit, control-char stripping, prompt-injection instructions, no side-effect tools, daily usage caps | `ai_bridge.py`, `foodsave_ai/assistant.py`, `routers/ai.py` |
| Dependency scanning (`pip-audit`) in CI | `.github/workflows/ci.yml` |

## Required before production
- **Admin MFA:** put `/admin` behind your identity provider (e.g. Google Workspace / Entra ID SSO with MFA) or add TOTP
  (`users.mfa_enabled` column is reserved). Restrict `/admin` by IP allow-list in Nginx.
- **Encrypt sensitive columns** (IBAN, phone) with application-level encryption or PostgreSQL `pgcrypto`, and enable
  disk encryption on the DB.
- **Distributed rate limiting:** replace the in-memory limiter with Redis (multi-instance deployments).
- **Data retention policy:** e.g. delete OTP rows > 30 days, push logs > 90 days, anonymise inactive accounts after N
  years; keep financial records as required by Kuwait law (confirm with counsel).
- Penetration test and a privacy notice reviewed by Kuwaiti counsel.
- Pin a `Content-Security-Policy` for the web clients once final asset hosts are known.
