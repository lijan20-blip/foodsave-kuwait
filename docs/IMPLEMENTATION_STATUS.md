# Implementation status & continuation guide

## Acceptance criteria (brief §35)
| Criterion | Status |
|---|---|
| Customer can register and authenticate (OTP +965, email/password) | ✅ |
| Merchant can register and undergo verification (documents, admin approve/reject) | ✅ |
| Authorised merchant can publish safe surplus food (enforced safety rules) | ✅ |
| Customer can discover offers (home sections, search, filters, map) | ✅ |
| Customer can reserve inventory (atomic, no overselling) | ✅ |
| Checkout works (coupons, idempotency) | ✅ |
| Payment works in demo mode (mock KNET, signed webhooks) | ✅ — real gateway adapter still to plug in |
| Merchant confirms collection via QR or PIN | ✅ (camera scan in portal, PIN fallback) |
| Sold-out and ineligible listings disabled automatically | ✅ (on purchase + scheduler) |
| Customers subscribe to offer notifications | ✅ (favourites, nearby, categories, price threshold, quiet hours, caps; push simulated until FCM is configured) |
| Completed orders update sustainability stats | ✅ |
| Admins manage users, merchants, listings, transactions | ✅ |
| Arabic and English work correctly | ✅ (web clients verified; Flutter not yet compiled) |
| Local DB installs and seeds | ✅ |
| Core app runs per documented setup | ✅ |
| Test results and remaining production requirements documented | ✅ `TESTING.md`, `LAUNCH_CHECKLIST.md` |

## Deviations from the original brief (and why)
| Brief | Delivered | Reason |
|---|---|---|
| Laravel backend + Filament admin | FastAPI backend + custom admin dashboard | The PHP package registry was blocked in the build environment, so Laravel couldn't be installed or tested. Python allowed every feature to be run and tested. |
| Installable APK/AAB/IPA | Flutter source + CI job that builds APK & AAB on GitHub | Flutter SDK / pub.dev / Android SDK unavailable in the build environment. iOS builds need macOS + Apple signing. |
| Food photography | Original code-drawn illustrations (`assets/generate_food_art.py`) | Stock photo hosts unreachable; illustrations are original and license-free. Replace with real merchant photos later. |
| Laravel Reverb real-time | Polling + push notifications | Add WebSockets (e.g. FastAPI WebSocket or a managed pub/sub) if live order boards are needed. |

## Next steps, in priority order
1. Push this repository to GitHub; let CI build the Android APK/AAB; fix anything `flutter analyze` reports.
2. Contract a KNET-capable gateway and implement its adapter in `backend/app/services/payments.py`.
3. Configure the SMS OTP provider, FCM push, Google Maps keys and (optionally) the OpenAI key.
4. Regulatory confirmations in `COMPLIANCE.md`; then staging deployment (`DEPLOYMENT.md`) with real pilot merchants.
5. Nice-to-haves: Google/Apple sign-in, WebSocket order board for merchants, delivery partner flow, merchant
   subscription billing, multi-photo uploads to S3, Arabic-first marketing site.

## Continuing development
- Data model: `backend/app/models.py` → after edits run `alembic revision --autogenerate`.
- Business rules: `backend/app/services/` (safety, inventory, orders, payments, engagement).
- Endpoints: `backend/app/routers/`. Regenerate API docs and schemas with `python tools/generate_db_artifacts.py`.
- Web demo snapshot for the offline preview: `python tools/export_demo_snapshot.py`.
- Add tests under `backend/tests/`, and keep `tools/e2e_*.py` green.
