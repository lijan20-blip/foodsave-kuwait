# Production launch checklist

## Legal & regulatory ⚖️
- [ ] PAFN guidance on platform licensing and on reselling surplus prepared food (see `COMPLIANCE.md`)
- [ ] Ministry of Commerce e-commerce registration; terms of use, refund policy and privacy policy reviewed by Kuwaiti counsel
- [ ] Payment gateway contract (KNET + cards + Apple Pay) and its PCI responsibilities
- [ ] Tax adviser opinion (VAT / commission invoicing)
- [ ] Charity and donation legal framework before enabling `donations_enabled`
- [ ] Trademark search and registration for "FoodSave Kuwait" / "فود سيف الكويت"

## Configuration
- [ ] `APP_ENV=production`, strong `APP_SECRET_KEY`, `OTP_DEV_MODE=false`, real `PAYMENT_GATEWAY`, `PAYMENT_WEBHOOK_SECRET`, `AI_INTERNAL_TOKEN` (the app refuses to boot otherwise)
- [ ] `CORS_ORIGINS` restricted to your domains; `DEMO_AUTO_REFRESH=false`
- [ ] No demo users or merchants in the production database
- [ ] Managed PostgreSQL with automated backups and point-in-time recovery; restore drill done
- [ ] TLS certificates; HSTS; admin behind SSO/MFA and an IP allow-list
- [ ] SMS sender ID approved; FCM configured; Google Maps keys restricted
- [ ] Impact CO₂e factor reviewed by a sustainability adviser
- [ ] Food-safety timing rules reviewed by a food-safety consultant (`services/safety.py`)

## Quality
- [ ] CI green: backend on SQLite and PostgreSQL, AI, Playwright UI, Flutter analyze/test/build
- [ ] `flutter analyze` clean and the app tested on physical Android and iOS devices (EN + AR)
- [ ] Load test of checkout and search (e.g. k6/Locust) at expected peak (Ramadan iftar hours)
- [ ] Penetration test; dependency audit clean
- [ ] Accessibility pass (screen readers, font scaling, contrast)

## Operations
- [ ] Uptime monitoring on `/health`, error tracking (Sentry), log retention
- [ ] Support process for food-safety reports (target response time), recall runbook
- [ ] Merchant onboarding pack (`MERCHANT_GUIDE.md`) and training session
- [ ] App Store / Google Play listings in English and Arabic, privacy labels, screenshots
