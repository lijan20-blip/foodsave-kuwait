# 🌱 FoodSave Kuwait — فود سيف الكويت

**Save Food. Save Money. Save the Planet.** · وفر الطعام، وفر المال، واحمِ البيئة.

An AI-powered surplus-food rescue marketplace for Kuwait. Restaurants, bakeries, supermarkets, hotels and caterers
list safe, unsold food at a discount. Customers discover it on a map, reserve, pay (KNET/card or cash), and collect
it with a QR code or PIN. Every collected order feeds a measurable impact dashboard.

| Component | Folder | Stack | Status |
|---|---|---|---|
| REST API (auth, marketplace, payments, safety, admin) | `backend/` | Python 3.13 · FastAPI · SQLAlchemy 2 · Alembic | ✅ 35 tests pass on SQLite **and** PostgreSQL 16 |
| AI engine + internal AI service | `ai-service/` | FastAPI · NumPy · scikit-learn · optional OpenAI | ✅ 10 tests pass |
| Customer app (installable PWA, EN/AR + RTL) | `web-app/` | Vanilla JS, no build step | ✅ Full purchase flow verified in Chromium |
| Merchant portal | `merchant-portal/` | Vanilla JS | ✅ Verified in Chromium |
| Admin dashboard | `admin-dashboard/` | Vanilla JS | ✅ Verified in Chromium |
| Native mobile app | `mobile-app/` | Flutter 3.27+ · Riverpod · Google Maps | ⚠️ Source complete, **not compiled yet** (no Flutter SDK in the build environment). CI builds the APK/AAB. |
| Database | `database/`, `backend/migrations/` | SQLite (demo) · PostgreSQL (production) | ✅ 56 tables, migrations verified on both |
| Deployment | `docker-compose.yml`, `docker/`, `infrastructure/`, `.github/` | Docker · Nginx · Redis · GitHub Actions | ⚠️ Compose file validated; images not built here (no Docker daemon) |

> **Why Python instead of Laravel?** The original brief asked for Laravel. The build environment couldn't reach the PHP package
> registry, so a Laravel backend could not be installed or tested there. The API was built with FastAPI so that every
> endpoint could be run and tested. The API contract (`docs/api/openapi.json`) is framework-neutral if you later port
> it to Laravel.

## 🌐 Live web app & Android download
- Web app (demo mode): https://lijan20-blip.github.io/foodsave-kuwait/
- Android APK: https://github.com/lijan20-blip/foodsave-kuwait/releases/download/android-latest/FoodSave-Kuwait.apk
- AI: FoodSave AI uses Google AI Studio (Gemini) when `GEMINI_API_KEY` is set on the server, else OpenAI, else built-in rules.

## ⚡ Quick start (5 minutes, no external services)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed --fresh                                # creates storage/foodsave.sqlite with demo data
uvicorn app.main:app --reload --port 8000
```

Open:
- Customer app → http://localhost:8000/app/ (on your phone: `http://<your-PC-IP>:8000/app/` → "Add to Home Screen")
- Merchant portal → http://localhost:8000/merchant/
- Admin dashboard → http://localhost:8000/admin/
- API docs (Swagger) → http://localhost:8000/docs

**Demo accounts** (password `Demo@12345` for all):

| Role | Login |
|---|---|
| Customer | `customer@demo.foodsave.kw` (or sign in with any Kuwait mobile number via OTP — dev code shown on screen) |
| Merchant (Al Bahar Bakery – Demo) | `merchant@demo.foodsave.kw` |
| Merchant awaiting verification | `pending@demo.foodsave.kw` |
| Admin / Super admin / Support | `admin@…` / `superadmin@…` / `support@demo.foodsave.kw` |
| Charity | `charity@demo.foodsave.kw` |

Promo codes: `RESCUE10`, `WELCOME500`. All merchants, listings and orders in the demo are **fictional** and labelled “(Demo)”.

**Docker:** `cp .env.example .env && docker compose up --build` → http://localhost:8080

## 📚 Documentation
| | |
|---|---|
| [Installation (Windows/macOS/Linux, Android/iOS)](docs/INSTALLATION.md) | [Cloud deployment & SSL](docs/DEPLOYMENT.md) |
| [Architecture](docs/ARCHITECTURE.md) | [Database & ER diagram](database/ER_DIAGRAM.md) · [DB guide](docs/DATABASE.md) |
| [API (OpenAPI)](docs/api/openapi.json) · [Postman](docs/api/FoodSave-Kuwait.postman_collection.json) | [Security & privacy](docs/SECURITY.md) |
| [Kuwait compliance research](docs/COMPLIANCE.md) | [Impact methodology](docs/IMPACT_METHODOLOGY.md) |
| [Integrations (payments, SMS, push, maps, OpenAI)](docs/INTEGRATIONS.md) | [Testing report](docs/TESTING.md) |
| [Customer guide](docs/USER_MANUAL.md) · [Merchant training](docs/MERCHANT_GUIDE.md) · [Admin manual](docs/ADMIN_MANUAL.md) | [Production launch checklist](docs/LAUNCH_CHECKLIST.md) |
| [Business model](docs/BUSINESS_MODEL.md) | [Implementation status & next steps](docs/IMPLEMENTATION_STATUS.md) |

## 🗂 Project structure
```
FoodSave-Kuwait/
  backend/            FastAPI app (app/), Alembic migrations, tests
  ai-service/         foodsave_ai engine (forecasting, pricing, recommendations, assistant) + FastAPI service
  web-app/            Customer PWA (EN/AR, RTL, dark mode, offline demo mode)
  merchant-portal/    Merchant web dashboard
  admin-dashboard/    Super-admin control panel
  mobile-app/         Flutter source (Android/iOS)
  database/           SQL schemas (SQLite & PostgreSQL), ER diagram, demo SQLite DB
  assets/             Original food illustrations & merchant logos (+ generator script)
  docker/ infrastructure/   Dockerfiles, Nginx, env templates, backup/restore scripts
  docs/               Manuals, API docs, screenshots
  tools/              Snapshot/export utilities and browser end-to-end tests
  releases/           Release notes
```
