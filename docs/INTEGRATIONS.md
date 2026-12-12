# External integrations (paid services / approvals required)

| Service | Purpose | Status in code | What you need |
|---|---|---|---|
| Kuwait payment gateway with KNET (e.g. MyFatoorah, Tap, or your bank's gateway) | Hosted payments, refunds, webhooks | `PaymentGateway` interface + `MockGateway`; `HostedGatewayStub` to fill in | Merchant account, API keys, webhook secret. Implement `create_session` / `refund` and map the provider webhook to `{event_id, provider_ref, status}`. |
| SMS provider (Kuwait-licensed sender ID) | OTP delivery | Dev mode returns the code; production hook marked in `routers/auth.py:request_otp` | SMS API credentials and an approved sender ID |
| Firebase Cloud Messaging | Push notifications | Notifications stored and push simulated in `push_logs` | Firebase project and service-account JSON → `FCM_CREDENTIALS_JSON`; add `firebase_messaging` to Flutter |
| Google Maps Platform | Native map, directions | Flutter `google_maps_flutter`; the PWA uses an offline stylised map + Google Maps directions links | Android/iOS API keys (restricted) |
| **Google AI Studio (Gemini API)** | FoodSave AI conversation & listing copy (preferred engine) | Implemented: Gemini function calling via REST, grounded on live inventory; falls back to OpenAI, then rules | Free key from https://aistudio.google.com → *Get API key* → set `GEMINI_API_KEY` (optional `GEMINI_MODEL`) on the server. Never put the key in the web or mobile app. |
| OpenAI API | FoodSave AI conversation & listing copy | Implemented with function calling, grounded on inventory; falls back to rules | `OPENAI_API_KEY`; usage caps are already enforced per user |
| Google / Apple Sign-In | Social login | Endpoint returns `501 not_configured` | OAuth client IDs; verify ID tokens server-side |
| Email (SES, SendGrid…) | Email verification, password reset, receipts | Dev tokens returned in non-production responses | SMTP/API credentials |
| WhatsApp Business (optional) | Alerts | Not implemented | Meta-approved WhatsApp Business account and templates |
| Business data APIs | Directory imports | CSV import with de-duplication; records stay unclaimed | Only licensed or authorised data. Never scrape competitor platforms. |
