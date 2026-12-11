# Changelog

## [1.0.0-mvp] — 2026-12-11
### Added
- FastAPI backend (96 endpoints): OTP and email auth, RBAC, merchant onboarding and verification, multi-branch,
  surplus listings with food-safety eligibility, map search, favourites, single-merchant cart, atomic reservations,
  idempotent checkout, mock KNET gateway with signed webhooks, QR/PIN pickup, cancellations and refunds, reviews,
  notifications with quiet hours and caps, loyalty levels and referrals, donations, impact metrics, settlements,
  recalls, audit log, directory import.
- AI: Ridge-regression surplus forecasting with a Kuwait calendar (weekend, Ramadan, holidays), explainable markdown
  pricing (merchant approval), explainable recommendations, bilingual listing writer, FoodSave AI assistant (OpenAI
  function calling, grounded on inventory, rule-based fallback).
- Customer PWA (EN/AR RTL, dark mode, offline demo mode), merchant portal, admin dashboard.
- Flutter mobile app source (Riverpod, Google Maps, QR, biometrics).
- 56-table schema, Alembic migrations, SQLite demo DB, PostgreSQL support, backup/restore scripts.
- Docker Compose (API, AI, scheduler, Redis, Nginx, optional Postgres), GitHub Actions CI.
- Documentation set and screenshots.
