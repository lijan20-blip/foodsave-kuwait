# Database guide

- **56 tables** defined in `backend/app/models.py` (all tables from the brief plus `api_tokens`, `role_permissions`,
  `merchant_documents`, `directory_records`, `listing_images`, `webhook_events`, `push_logs`, `ai_usage`,
  `sales_history`, `donation_collections`, …).
- ER diagram: [`database/ER_DIAGRAM.md`](../database/ER_DIAGRAM.md) (Mermaid).
- SQL schemas: `database/schema.sqlite.sql`, `database/schema.postgres.sql` (both generated from the models; the
  PostgreSQL one was loaded into PostgreSQL 16 successfully).
- Demo database: `database/foodsave-demo.sqlite` (seeded; copy to `backend/storage/foodsave.sqlite`).
- Money: `INTEGER` fils. Timestamps: UTC. JSON columns for flexible lists (dietary tags, settings).
- Integrity: foreign keys (SQLite `PRAGMA foreign_keys=ON`), unique constraints (idempotency keys, webhook event IDs,
  one review per order, one impact row per order), check constraints (quantity ≥ 0, rating 1–5), indexes on hot paths
  (listing status + pickup end, branch geo, foreign keys).

## Migrations (Alembic)
```bash
cd backend
alembic upgrade head                                   # apply
alembic revision --autogenerate -m "add column X"      # after editing models.py
alembic downgrade -1                                   # roll back one
```
The initial migration was verified on SQLite and PostgreSQL 16.

## Switching SQLite → PostgreSQL
Set `DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/foodsave`, run `alembic upgrade head`, then seed reference
data. The full test suite passes on both engines (`TEST_DATABASE_URL=… pytest`).

## Backup / restore
`infrastructure/scripts/backup.sh` and `restore.sh`. Both were tested here on SQLite and PostgreSQL.
