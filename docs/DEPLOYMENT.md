# Cloud deployment guide

The stack is container-first and cloud-neutral (AWS, Azure, Google Cloud or any VPS).

## MVP (single server, low cost)
1. Ubuntu 24.04 VM (2 vCPU / 4 GB RAM is enough for launch), Docker + Compose plugin installed.
2. `git clone` the repo, `cp infrastructure/env.production.example .env`, fill in secrets (use your cloud's secret manager in CI/CD).
3. Use managed PostgreSQL if possible (RDS / Azure Database / Cloud SQL), or `docker compose --profile postgres up -d`.
4. `docker compose up -d --build` — the API container runs `alembic upgrade head` on start.
5. Seed reference data **without demo merchants** for production: create governorates/areas/categories via
   `python -m app.seed` on staging only, or copy the reference rows. *Never ship demo accounts to production.*

## SSL / HTTPS
Option A — cloud load balancer with a managed certificate (recommended), forwarding to Nginx :80.
Option B — Certbot on the host:
```bash
sudo apt install certbot
sudo certbot certonly --standalone -d api.your-domain.kw -d app.your-domain.kw
```
Then add a `listen 443 ssl;` server block to `infrastructure/nginx.conf` with
`ssl_certificate /etc/letsencrypt/live/<domain>/fullchain.pem;` and `ssl_certificate_key …/privkey.pem;`,
mount `/etc/letsencrypt` into the nginx container, and redirect port 80 → 443. HSTS is sent automatically in production.

## Storage
Merchant documents are stored under `backend/storage/private` (a Docker volume). For multi-instance deployments use an
S3-compatible bucket (AWS S3, Azure Blob via S3 gateway, GCS interoperability, or MinIO) with private ACLs and
signed URLs. Swap the write in `routers/merchant.py:upload_document` for your bucket client.

## Workers & scheduling
`scheduler` service runs `python -m app.jobs --loop` (one replica only). Push notifications use Firebase when
`FCM_CREDENTIALS_JSON` is set; otherwise they are written to `push_logs` as `simulated`.

## Environments
| | local | staging | production |
|---|---|---|---|
| Template | `.env.example` | `infrastructure/env.staging.example` | `infrastructure/env.production.example` |
| DB | SQLite | PostgreSQL | Managed PostgreSQL + PITR backups |
| OTP dev mode | on | on (test numbers) | **off** (enforced) |
| Payments | mock | gateway sandbox | gateway live (mock **refused**) |

## Backups
`infrastructure/scripts/backup.sh` (SQLite online backup / `pg_dump`), keeps 14 copies. Cron example:
`0 2 * * * cd /opt/foodsave && DATABASE_URL=... infrastructure/scripts/backup.sh /var/backups/foodsave`.
Restore with `restore.sh`. Copy backups off-site (bucket with lifecycle rules). Test restores monthly.

## Monitoring & errors
- Health: `GET /health` (DB check) — wire to uptime monitoring.
- Logs: container stdout → CloudWatch / Azure Monitor / Cloud Logging.
- Error tracking: add `sentry-sdk[fastapi]` and `sentry_sdk.init(dsn=...)` in `app/main.py`.

## Updates
`git pull && docker compose up -d --build` (migrations run automatically). Roll back with the previous image tag and
`alembic downgrade -1` if a migration must be reverted.

## CI/CD
`.github/workflows/ci.yml` runs backend tests on SQLite and PostgreSQL, migrations, AI tests, a dependency audit,
Playwright UI tests, builds the Flutter APK/AAB (downloadable artifacts) and builds Docker images. Add a deploy job
(e.g. SSH + `docker compose pull && up -d`, or your cloud's container service) gated on the `main` branch.
