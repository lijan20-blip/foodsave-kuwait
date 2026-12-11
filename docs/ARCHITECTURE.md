# Architecture

```mermaid
flowchart TB
  subgraph Clients
    A[Flutter app<br/>Android / iOS]
    B[Customer PWA<br/>/app]
    C[Merchant portal<br/>/merchant]
    D[Admin dashboard<br/>/admin]
  end
  N[Nginx<br/>TLS, rate limit] --> API
  A & B & C & D --> N
  subgraph Core
    API[FoodSave API · FastAPI<br/>auth · listings · cart · orders · payments<br/>safety · donations · impact · admin]
    SCH[Scheduler<br/>expire reservations · auto-disable listings<br/>pickup reminders]
    AI[AI service · FastAPI<br/>forecast · pricing · recommendations<br/>listing writer]
  end
  API -- internal token --> AI
  API --> DB[(PostgreSQL / SQLite)]
  SCH --> DB
  API --> R[(Redis<br/>rate limits · cache)]
  API -. optional .-> OAI[OpenAI API<br/>FoodSave AI]
  API -. webhooks .-> PG[Licensed payment gateway<br/>KNET · Visa · Mastercard · Apple Pay]
  API -. optional .-> FCM[Firebase Cloud Messaging]
  API -. optional .-> SMS[SMS OTP provider]
  A -. maps .-> GM[Google Maps]
```

## Key design decisions
| Concern | Decision |
|---|---|
| Money | Integer **fils** everywhere (1 KWD = 1000 fils). API returns `{fils, kwd, display}`. |
| Overselling | Atomic conditional `UPDATE … SET qty = qty - n WHERE qty >= n`. Tested with 40 parallel buyers on SQLite and PostgreSQL. |
| Double charging | Client idempotency key per checkout (unique), webhook event de-duplication table, signed webhooks (HMAC-SHA256). |
| Reservation expiry | 15-minute holds; scheduler returns stock. Payment arriving after expiry is auto-refunded. |
| Food safety | Server-side eligibility rules (merchant verified + declaration, mandatory allergen declaration, safe-until ≥ pickup end, use-by checks, max hours since preparation by storage type, banned "plate leftover" terms). Listings auto-expire. Admin suspension and recall with buyer notifications. |
| Impact | One `sustainability_metrics` row per **collected** order/donation (unique constraint prevents double counting). CO₂e is a configurable, labelled estimate. |
| AI grounding | The assistant turns questions into search filters; the backend runs the real inventory search; answers only cite returned items. No AI tool can pay, change safety data or approve listings. Rule-based fallback when no OpenAI key. |
| Pricing AI | Recommendations stored as `ai_recommendations` (pending) and applied only after merchant approval, never below the merchant's minimum price. |
| Auth | Opaque bearer tokens (hashed at rest, revocable) like Laravel Sanctum; scrypt password hashing; OTP hashed with HMAC, 5-minute TTL, 5 attempts, 60 s resend cooldown, 5/hour cap. |
| RBAC | Roles: customer, merchant, merchant_staff, charity, delivery, support, admin, super_admin. Permission matrix in `security.py`, seeded into `roles/permissions`. |
| i18n | Every user-facing entity has `_en` and `_ar` fields; clients switch direction (RTL) with the language. |
| Demo safety | `Settings.validate()` refuses to start production with dev OTP, mock payments or default secrets. |

## Request lifecycle: rescue purchase
1. `POST /cart/items` (single-merchant cart) → `POST /checkout` with an idempotency key
2. The API reserves stock atomically, creates an order (`pending_payment`) and a payment session at the gateway
3. The customer pays on the provider-hosted page; the gateway calls `POST /payments/webhook/{provider}` (signed)
4. The order becomes `paid`, and a pickup PIN and QR token are generated; the customer and merchant are notified
5. The merchant scans the QR or enters the PIN → `POST /merchant/pickup/redeem` → `collected` → impact recorded, points awarded, referral rewarded
