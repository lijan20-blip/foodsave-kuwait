# Business model (configurable — no revenue projections are hard-coded)

| Stream | Where it's configured |
|---|---|
| Commission on completed rescue orders (default 15%, per-merchant override `merchants.commission_bps`) | `PLATFORM_COMMISSION_BPS`, `application_settings.commission` |
| Merchant subscription plans (Starter / Pro / Enterprise; placeholder prices) | `application_settings.subscription_plans` |
| Premium analytics & AI forecasting | Pro plan feature flag (to gate in a later release) |
| Featured merchant placement | `merchants.is_featured` |
| Clearly labelled sponsored banners | `promotions.is_sponsored` (shown as "Sponsored") |
| Corporate sustainability / ESG reporting | Admin impact CSV export; enterprise reporting roadmap |
| Optional delivery fees | Delivery partner role reserved (`delivery`); not enabled in the MVP |

Settlements: `POST /admin/settlements/generate` computes gross, commission and net per merchant for a period. Tax
treatment is a setting (currently off) pending advice.
