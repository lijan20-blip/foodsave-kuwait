# Installation guide

## Requirements
- Python **3.11+** (tested with 3.13)
- Optional: Docker Desktop, PostgreSQL 14+, Flutter 3.27+ (for the native app), Node is **not** required.

## Windows
```powershell
cd FoodSave-Kuwait\backend
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed --fresh
uvicorn app.main:app --reload --port 8000
```
## macOS / Linux
```bash
cd FoodSave-Kuwait/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed --fresh
uvicorn app.main:app --reload --port 8000
```
Open http://localhost:8000/app/ · /merchant/ · /admin/ · /docs

## Open the app on a phone (PWA)
1. Run the server with `--host 0.0.0.0`.
2. On a phone on the same Wi-Fi, open `http://<computer-LAN-IP>:8000/app/`.
3. Use **Add to Home Screen** (iOS Safari: Share → Add to Home Screen; Android Chrome: ⋮ → Install app).
   Geolocation and service workers need HTTPS outside `localhost`; use a tunnel or deploy with TLS for full PWA behaviour.

## AI service as a separate process (optional)
```bash
cd ai-service && pip install -r requirements.txt
AI_INTERNAL_TOKEN=change-me uvicorn main:app --port 8001
# then start the API with
AI_SERVICE_URL=http://localhost:8001 AI_INTERNAL_TOKEN=change-me uvicorn app.main:app --port 8000
```
Without `AI_SERVICE_URL` the API runs the same engine in-process. Set `OPENAI_API_KEY` to enable OpenAI for FoodSave AI
and the listing writer; without it, the rule-based engines are used.

## PostgreSQL
```bash
createdb foodsave
export DATABASE_URL=postgresql+psycopg2://USER:PASS@localhost:5432/foodsave
cd backend && alembic upgrade head && python -m app.seed
```

## Scheduler (required for auto-expiry, reservation release, reminders)
```bash
cd backend && python -m app.jobs --loop     # runs every 60 s
```
Or call `POST /api/v1/admin/jobs/run` from the admin dashboard ("Run scheduler jobs").

## Demo data refresh
Demo listings have real pickup windows that end after a few hours. On startup (non-production) the API refreshes them
automatically when most have expired. To force a refresh: `python -m app.seed --refresh-listings`.

## Flutter app (Android emulator, physical Android, iOS simulator)
See `mobile-app/README.md`. Summary:
```bash
cd mobile-app
bash tool/prepare_platforms.sh          # generates android/ & ios/ and applies permissions
flutter run --dart-define=API_BASE=http://10.0.2.2:8000     # Android emulator
flutter run --dart-define=API_BASE=http://localhost:8000    # iOS simulator (macOS + Xcode)
flutter run --dart-define=API_BASE=http://192.168.1.20:8000 # physical device on same Wi-Fi
```
For plain-HTTP testing on Android run the prep script with `ALLOW_CLEARTEXT=true`.

## Running the tests
```bash
cd backend && pip install -r requirements-dev.txt && pytest -q
TEST_DATABASE_URL=postgresql+psycopg2://postgres@localhost/foodsave_test pytest -q   # against PostgreSQL
cd ../ai-service && pytest -q
# Browser end-to-end (server running on :8000):
python -m playwright install chromium && python tools/e2e_screenshots.py && python tools/e2e_portals.py
```
