# Administrator manual (`/admin/`)

Roles: **support** (tickets, orders, refunds, safety reports), **admin** (plus merchant and charity verification,
listing moderation, users, settlements, logs), **super_admin** (plus role changes and settings edits). Every action is
written to the audit log.

| Section | What you can do |
|---|---|
| Overview | Kuwait-wide KPIs (customers, merchants, active listings, GMV, commission, impact), orders per day, governorate breakdown. **Run scheduler jobs** forces expiry and reminder jobs. |
| Merchants | Filter by status; review documents; **Approve**, **Reject** (reason required, shared with the merchant), **Suspend** (also suspends their live listings), **Reinstate**. |
| Listings | Moderate any listing: **Suspend / Reinstate**, or **Recall**, which suspends it and notifies every customer who bought it. |
| Food safety | Customer reports: **Investigate**, **Suspend listing**, **Resolve** (with notes). Food safety takes priority over sales. |
| Orders & refunds | View all orders; **Refund / cancel**. Stock is returned and the customer is refunded through the gateway. |
| Payments | Payments and refunds ledger; **Generate settlements** (gross, commission, net per merchant). |
| Users | Activate or deactivate accounts. Role changes are super_admin only, via the API. |
| Charities | Verify or suspend charity partners. |
| Support | Customer tickets and disputes. |
| Directory | Import authorised business lists (CSV). Duplicates are skipped. Records stay *unclaimed* and can't sell. |
| Audit log / Push log | Security trail; notification delivery (simulated, sent, or suppressed by quiet hours or caps). |
| Settings | Commission, subscription plans (placeholder prices), tax flag, donations toggle, cash-on-pickup toggle. |

**Merchant verification checklist:** commercial registration is valid and matches the business name; food licence is
valid for the premises type; the authorised representative matches the documents; the branch location is inside
Kuwait and plausible; the safety declaration is accepted.
