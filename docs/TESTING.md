# Testing report

Executed on 11 Dec 2026 in the build environment (Linux, Python 3.13, PostgreSQL 16.x, Chromium via Playwright).
Only results that actually ran are listed.

| Suite | Command | Result |
|---|---|---|
| Backend API (SQLite) | `cd backend && pytest -q` | ✅ **35 passed** |
| Backend API (PostgreSQL 16) | `TEST_DATABASE_URL=postgresql+psycopg2://… pytest -q` | ✅ **35 passed** |
| AI engine & AI service | `cd ai-service && pytest -q` | ✅ **10 passed** |
| Customer app end-to-end (Chromium, mobile viewport) | `python tools/e2e_screenshots.py` | ✅ Onboarding → map → listing → OTP sign-in → cart + coupon → KNET (mock) → QR order → orders → AI assistant → profile/impact → notifications → Arabic RTL → dark mode; **0 JS errors** |
| Merchant + admin portals (Chromium, desktop) | `python tools/e2e_portals.py` | ✅ Login → dashboard → AI-written listing → publish → listings → AI forecast → redeem page; admin overview → merchant verification → safety → audit → settings; **0 JS errors** |
| Alembic migrations | `alembic upgrade head` | ✅ SQLite and PostgreSQL (56 tables + version table) |
| Generated PostgreSQL schema | `psql -f database/schema.postgres.sql` | ✅ 56 tables created |
| Backup / restore scripts | `infrastructure/scripts/backup.sh`, `restore.sh` | ✅ SQLite (gzip) and PostgreSQL (`pg_dump` custom) round-trip |
| docker-compose.yml | `docker compose config -q` | ✅ Valid (images **not** built — no Docker daemon available) |
| GitHub Actions workflow | YAML parse | ✅ Valid (not yet executed on GitHub) |
| Flutter app | `flutter analyze / test / build` | ❌ **Not run** — Flutter SDK and pub.dev were unreachable. Source is written to compile on Flutter 3.27+; CI runs analyze, test and the APK/AAB build. Includes widget/unit tests in `mobile-app/test/`. |

## Coverage of required scenarios
| Requirement | Covered by |
|---|---|
| Authentication, OTP expiry/attempts/cooldown, Kuwait phone validation | `test_auth_roles.py` |
| Role & permission boundaries | `test_role_boundaries` |
| Product listing + food-eligibility rules (11 rejection cases) | `test_listings_safety.py` |
| Map / location search, dietary & allergen filters, governorate filter | `test_search_filters` |
| Inventory concurrency (40 parallel buyers, 5 units) | `test_concurrent_buyers_never_oversell` |
| Payment webhooks (signature, dedup), failed payment, late payment auto-refund, idempotent checkout | `test_orders_payments.py` |
| Refunds & cancellations, recall notifications | `test_cancel_paid_order_refunds_and_restocks`, `test_admin_recall_notifies_buyers_and_refund` |
| Notifications (favourite-merchant alerts, daily cap, transactional bypass) | `test_merchant_publishes_listing_and_followers_are_alerted`, `test_marketing_push_respects_daily_cap` |
| Expiry & sold-out auto-disable | `test_auto_disable_expired_and_sold_out` |
| Full workflow merchant → listing → purchase → QR collection → impact & rewards | `test_full_rescue_flow_updates_impact_and_rewards` + browser E2E |
| Arabic / RTL | `test_home_is_bilingual`, browser E2E (dir=rtl asserted), Flutter widget test |
| AI grounding & prompt-injection safety, OpenAI function-calling path (mocked) | `test_ai_merchant_admin.py`, `ai-service/tests` |
| Production safety (dev OTP refused, insecure config refused) | `test_production_refuses_insecure_config`, `test_production_never_returns_dev_otp` |

## Not yet done (recommended before launch)
- Load and performance testing (k6/Locust) of search and checkout.
- Formal accessibility audit (VoiceOver/TalkBack). The UI uses semantic buttons, labels and 44 px+ touch targets, and
  respects reduced motion.
- External penetration test.
- Tests on physical Android and iOS devices.

## Test inventory
### Backend tests (identical results on SQLite and PostgreSQL 16)
```
tests/test_ai_merchant_admin.py::test_assistant_answers_only_from_inventory
tests/test_ai_merchant_admin.py::test_assistant_prompt_injection_has_no_side_effects
tests/test_ai_merchant_admin.py::test_merchant_dashboard_forecast_and_pricing_approval
tests/test_ai_merchant_admin.py::test_listing_writer_never_fills_safety_fields
tests/test_ai_merchant_admin.py::test_merchant_csv_export
tests/test_ai_merchant_admin.py::test_admin_dashboard_and_settlements
tests/test_ai_merchant_admin.py::test_directory_import_dedupes_and_stays_unclaimed
tests/test_auth_roles.py::test_kuwait_phone_validation
tests/test_auth_roles.py::test_otp_login_creates_customer
tests/test_auth_roles.py::test_otp_wrong_code_lockout_and_cooldown
tests/test_auth_roles.py::test_email_register_login_logout_delete
tests/test_auth_roles.py::test_password_reset_revokes_sessions
tests/test_auth_roles.py::test_role_boundaries
tests/test_auth_roles.py::test_production_refuses_insecure_config
tests/test_auth_roles.py::test_production_never_returns_dev_otp
tests/test_listings_safety.py::test_merchant_publishes_listing_and_followers_are_alerted
tests/test_listings_safety.py::test_safety_rules_block_unsafe_listings
tests/test_listings_safety.py::test_unverified_merchant_cannot_publish_until_admin_approves
tests/test_listings_safety.py::test_merchant_registration_and_document_upload
tests/test_listings_safety.py::test_auto_disable_expired_and_sold_out
tests/test_listings_safety.py::test_search_filters
tests/test_listings_safety.py::test_home_is_bilingual
tests/test_orders_payments.py::test_full_rescue_flow_updates_impact_and_rewards
tests/test_orders_payments.py::test_other_merchant_cannot_redeem_and_pin_lockout
tests/test_orders_payments.py::test_checkout_is_idempotent
tests/test_orders_payments.py::test_webhook_security_and_dedup
tests/test_orders_payments.py::test_failed_payment_releases_inventory
tests/test_orders_payments.py::test_unpaid_reservation_expires_and_late_payment_is_refunded
tests/test_orders_payments.py::test_cancel_paid_order_refunds_and_restocks
tests/test_orders_payments.py::test_coupon_and_cash_on_pickup
tests/test_orders_payments.py::test_cart_single_merchant_rule
tests/test_orders_payments.py::test_concurrent_buyers_never_oversell
tests/test_orders_payments.py::test_admin_recall_notifies_buyers_and_refund
tests/test_orders_payments.py::test_marketing_push_respects_daily_cap
tests/test_orders_payments.py::test_donation_flow
```
### AI engine tests
```
tests/test_engine.py::test_calendar
tests/test_engine.py::test_forecast_model_learns_weekday_pattern
tests/test_engine.py::test_forecast_fallbacks
tests/test_engine.py::test_pricing_respects_floor_and_urgency
tests/test_engine.py::test_recommendations_respect_dietary_and_explain
tests/test_engine.py::test_parse_query_en_ar
tests/test_engine.py::test_compose_answer_empty_and_bilingual
tests/test_engine.py::test_openai_path_is_grounded_by_tool_calls
tests/test_engine.py::test_listing_writer_rules
tests/test_engine.py::test_service_requires_internal_token
```
