# FoodSave Kuwait — Entity Relationship Diagram

56 tables. Generated from the SQLAlchemy models. Renders on GitHub (Mermaid).

```mermaid
erDiagram
    categories ||--o{ categories : "parent_id"
    users ||--o{ ai_usage : "user_id"
    users ||--o{ api_tokens : "user_id"
    governorates ||--o{ areas : "governorate_id"
    users ||--o{ audit_logs : "actor_id"
    users ||--o{ carts : "user_id"
    governorates ||--o{ charities : "governorate_id"
    users ||--o{ charities : "user_id"
    users ||--o{ device_tokens : "user_id"
    users ||--o{ merchants : "verified_by"
    users ||--o{ merchants : "owner_id"
    users ||--o{ notification_preferences : "user_id"
    users ||--o{ notifications : "user_id"
    users ||--o{ push_logs : "user_id"
    users ||--o{ referrals : "referrer_id"
    users ||--o{ referrals : "referee_id"
    permissions ||--o{ role_permissions : "permission_id"
    roles ||--o{ role_permissions : "role_id"
    users ||--o{ user_profiles : "user_id"
    governorates ||--o{ addresses : "governorate_id"
    areas ||--o{ addresses : "area_id"
    users ||--o{ addresses : "user_id"
    merchants ||--o{ ai_predictions : "merchant_id"
    merchants ||--o{ directory_records : "claimed_merchant_id"
    merchants ||--o{ merchant_branches : "merchant_id"
    governorates ||--o{ merchant_branches : "governorate_id"
    areas ||--o{ merchant_branches : "area_id"
    merchants ||--o{ merchant_documents : "merchant_id"
    merchants ||--o{ sales_history : "merchant_id"
    merchants ||--o{ settlements : "merchant_id"
    merchant_branches ||--o{ merchant_operating_hours : "branch_id"
    users ||--o{ merchant_staff : "user_id"
    merchant_branches ||--o{ merchant_staff : "branch_id"
    merchants ||--o{ merchant_staff : "merchant_id"
    coupons ||--o{ orders : "coupon_id"
    users ||--o{ orders : "user_id"
    merchant_branches ||--o{ orders : "branch_id"
    merchants ||--o{ orders : "merchant_id"
    users ||--o{ surplus_listings : "safety_confirmed_by"
    merchants ||--o{ surplus_listings : "merchant_id"
    merchant_branches ||--o{ surplus_listings : "branch_id"
    categories ||--o{ surplus_listings : "category_id"
    surplus_listings ||--o{ ai_recommendations : "listing_id"
    users ||--o{ ai_recommendations : "decided_by"
    merchants ||--o{ ai_recommendations : "merchant_id"
    carts ||--o{ cart_items : "cart_id"
    surplus_listings ||--o{ cart_items : "listing_id"
    charities ||--o{ donations : "charity_id"
    surplus_listings ||--o{ donations : "listing_id"
    merchants ||--o{ donations : "merchant_id"
    users ||--o{ favorites : "user_id"
    merchants ||--o{ favorites : "merchant_id"
    surplus_listings ||--o{ favorites : "listing_id"
    surplus_listings ||--o{ food_safety_reports : "listing_id"
    orders ||--o{ food_safety_reports : "order_id"
    users ||--o{ food_safety_reports : "user_id"
    surplus_listings ||--o{ inventory_reservations : "listing_id"
    orders ||--o{ inventory_reservations : "order_id"
    users ||--o{ inventory_reservations : "user_id"
    surplus_listings ||--o{ inventory_transactions : "listing_id"
    surplus_listings ||--o{ listing_allergens : "listing_id"
    surplus_listings ||--o{ listing_images : "listing_id"
    orders ||--o{ loyalty_points : "order_id"
    users ||--o{ loyalty_points : "user_id"
    surplus_listings ||--o{ order_items : "listing_id"
    orders ||--o{ order_items : "order_id"
    users ||--o{ order_status_history : "actor_id"
    orders ||--o{ order_status_history : "order_id"
    orders ||--o{ payments : "order_id"
    users ||--o{ pickup_codes : "redeemed_by"
    orders ||--o{ pickup_codes : "order_id"
    users ||--o{ price_history : "changed_by"
    surplus_listings ||--o{ price_history : "listing_id"
    users ||--o{ product_recalls : "created_by"
    merchants ||--o{ product_recalls : "merchant_id"
    surplus_listings ||--o{ product_recalls : "listing_id"
    orders ||--o{ reviews : "order_id"
    users ||--o{ reviews : "user_id"
    merchants ||--o{ reviews : "merchant_id"
    orders ||--o{ support_tickets : "order_id"
    users ||--o{ support_tickets : "user_id"
    users ||--o{ support_tickets : "assigned_to"
    donations ||--o{ donation_collections : "donation_id"
    users ||--o{ donation_collections : "confirmed_by"
    users ||--o{ refunds : "created_by"
    orders ||--o{ refunds : "order_id"
    payments ||--o{ refunds : "payment_id"
    merchants ||--o{ sustainability_metrics : "merchant_id"
    donations ||--o{ sustainability_metrics : "donation_id"
    governorates ||--o{ sustainability_metrics : "governorate_id"
    orders ||--o{ sustainability_metrics : "order_id"
    users ||--o{ sustainability_metrics : "user_id"
    application_settings {
        string key PK
        json value
    }
    categories {
        integer id PK
        string slug
        string name_en
        string name_ar
        string icon
        integer parent_id FK
        integer sort
    }
    coupons {
        integer id PK
        string code
        string kind
        integer value
        integer max_discount_fils
        integer min_order_fils
        integer max_uses
        integer used_count
        integer per_user_limit
        datetime starts_at
        datetime ends_at
        boolean is_active
    }
    governorates {
        integer id PK
        string slug
        string name_en
        string name_ar
        float lat
        float lng
    }
    otp_verifications {
        integer id PK
        string phone
        string code_hash
        string purpose
        integer attempts
        datetime expires_at
        datetime consumed_at
        string ip
        datetime created_at
    }
    permissions {
        integer id PK
        string slug
    }
    promotions {
        integer id PK
        string title_en
        string title_ar
        string subtitle_en
        string subtitle_ar
        string image_url
        string link
        boolean is_sponsored
        boolean is_active
        integer sort
    }
    roles {
        integer id PK
        string slug
        string name
    }
    users {
        integer id PK
        string name
        string email
        string phone
        string password_hash
        string role
        string locale
        boolean is_active
        datetime phone_verified_at
        datetime email_verified_at
        datetime privacy_consent_at
        boolean mfa_enabled
        string referral_code
        boolean is_demo
        datetime deleted_at
        datetime created_at
    }
    webhook_events {
        integer id PK
        string provider
        string event_id
        json payload
        datetime processed_at
    }
    ai_usage {
        integer id PK
        integer user_id FK
        string feature
        string engine
        datetime created_at
    }
    api_tokens {
        integer id PK
        integer user_id FK
        string token_hash
        string name
        datetime expires_at
        datetime last_used_at
        datetime created_at
    }
    areas {
        integer id PK
        integer governorate_id FK
        string name_en
        string name_ar
        float lat
        float lng
    }
    audit_logs {
        integer id PK
        integer actor_id FK
        string action
        string entity
        integer entity_id
        json meta
        string ip
        datetime created_at
    }
    carts {
        integer id PK
        integer user_id FK
    }
    charities {
        integer id PK
        integer user_id FK
        string name_en
        string name_ar
        string license_number
        string contact_phone
        integer governorate_id FK
        string status
        boolean is_demo
        datetime created_at
    }
    device_tokens {
        integer id PK
        integer user_id FK
        string token
        string platform
        datetime created_at
    }
    merchants {
        integer id PK
        integer owner_id FK
        string name_en
        string name_ar
        string category
        string commercial_registration
        string food_license_number
        string representative_name
        string email
        string phone
        string logo_url
        string cover_url
        string status
        text rejection_reason
        integer commission_bps
        string settlement_iban
        datetime agreement_accepted_at
        datetime safety_declared_at
        datetime verified_at
        integer verified_by FK
        float rating_avg
        integer rating_count
        boolean is_featured
        boolean is_demo
        datetime created_at
    }
    notification_preferences {
        integer user_id PK
        boolean push_enabled
        boolean email_enabled
        boolean sms_enabled
        boolean nearby_alerts
        float nearby_radius_km
        boolean favorite_merchant_alerts
        json categories
        integer price_threshold_fils
        integer max_per_day
        string quiet_start
        string quiet_end
    }
    notifications {
        integer id PK
        integer user_id FK
        string kind
        string title_en
        string title_ar
        text body_en
        text body_ar
        json data
        datetime read_at
        datetime created_at
    }
    push_logs {
        integer id PK
        integer user_id FK
        string channel
        json payload
        string status
        boolean marketing
        datetime created_at
    }
    referrals {
        integer id PK
        integer referrer_id FK
        integer referee_id FK
        datetime rewarded_at
        datetime created_at
    }
    role_permissions {
        integer role_id PK
        integer permission_id PK
    }
    user_profiles {
        integer user_id PK
        json dietary
        json favorite_categories
        integer budget_fils
        float lat
        float lng
        boolean personalization_consent
    }
    addresses {
        integer id PK
        integer user_id FK
        string label
        integer governorate_id FK
        integer area_id FK
        string block
        string street
        string avenue
        string building
        string floor
        string paci_number
        float lat
        float lng
        datetime created_at
    }
    ai_predictions {
        integer id PK
        integer merchant_id FK
        string category_slug
        string target_date
        float predicted_units
        float lower
        float upper
        string method
        datetime created_at
    }
    directory_records {
        integer id PK
        string name
        string category
        string governorate
        string area
        string source
        string status
        integer claimed_merchant_id FK
        datetime created_at
    }
    merchant_branches {
        integer id PK
        integer merchant_id FK
        string name_en
        string name_ar
        integer governorate_id FK
        integer area_id FK
        string block
        string street
        string building
        float lat
        float lng
        string phone
        text collection_instructions
        boolean is_active
    }
    merchant_documents {
        integer id PK
        integer merchant_id FK
        string doc_type
        string file_path
        string original_name
        string mime
        string status
        datetime created_at
    }
    sales_history {
        integer id PK
        integer merchant_id FK
        string day
        string category_slug
        integer units_prepared
        integer units_sold
        boolean is_demo
    }
    settlements {
        integer id PK
        integer merchant_id FK
        datetime period_start
        datetime period_end
        integer orders_count
        integer gross_fils
        integer commission_fils
        integer refunds_fils
        integer net_fils
        string status
        datetime created_at
    }
    merchant_operating_hours {
        integer id PK
        integer branch_id FK
        integer weekday
        string opens
        string closes
    }
    merchant_staff {
        integer id PK
        integer merchant_id FK
        integer user_id FK
        string staff_role
        integer branch_id FK
    }
    orders {
        integer id PK
        string code
        integer user_id FK
        integer merchant_id FK
        integer branch_id FK
        string status
        integer subtotal_fils
        integer discount_fils
        integer total_fils
        integer savings_fils
        integer commission_fils
        integer coupon_id FK
        string payment_method
        string idempotency_key
        datetime pickup_deadline
        datetime paid_at
        datetime collected_at
        datetime cancelled_at
        datetime created_at
    }
    surplus_listings {
        integer id PK
        integer merchant_id FK
        integer branch_id FK
        integer category_id FK
        string title_en
        string title_ar
        text description_en
        text description_ar
        string listing_type
        integer original_price_fils
        integer price_fils
        integer min_price_fils
        integer quantity_total
        integer quantity_available
        float est_weight_kg
        datetime pickup_start
        datetime pickup_end
        datetime safe_until
        datetime prepared_at
        string date_label_type
        datetime date_label_value
        string storage
        text storage_instructions
        text ingredients
        boolean allergens_declared
        json dietary
        boolean donation_eligible
        datetime safety_confirmed_at
        integer safety_confirmed_by FK
        string status
        string status_reason
        boolean is_flash
        string image_url
        datetime publish_at
        datetime published_at
        boolean is_demo
        datetime created_at
    }
    ai_recommendations {
        integer id PK
        integer merchant_id FK
        integer listing_id FK
        string kind
        json payload
        string status
        integer decided_by FK
        datetime decided_at
        datetime created_at
    }
    cart_items {
        integer id PK
        integer cart_id FK
        integer listing_id FK
        integer quantity
    }
    donations {
        integer id PK
        integer listing_id FK
        integer merchant_id FK
        integer charity_id FK
        integer quantity
        string status
        datetime pickup_at
        datetime safety_ack_at
        datetime created_at
    }
    favorites {
        integer id PK
        integer user_id FK
        integer merchant_id FK
        integer listing_id FK
        datetime created_at
    }
    food_safety_reports {
        integer id PK
        integer user_id FK
        integer listing_id FK
        integer order_id FK
        string reason
        text details
        string status
        text resolution
        datetime created_at
    }
    inventory_reservations {
        integer id PK
        integer user_id FK
        integer listing_id FK
        integer quantity
        string status
        integer order_id FK
        datetime expires_at
        datetime created_at
    }
    inventory_transactions {
        integer id PK
        integer listing_id FK
        integer delta
        string reason
        string ref
        datetime created_at
    }
    listing_allergens {
        integer listing_id PK
        string allergen PK
    }
    listing_images {
        integer id PK
        integer listing_id FK
        string url
        integer sort
    }
    loyalty_points {
        integer id PK
        integer user_id FK
        integer points
        string reason
        integer order_id FK
        datetime created_at
    }
    order_items {
        integer id PK
        integer order_id FK
        integer listing_id FK
        string title_en
        string title_ar
        integer quantity
        integer unit_price_fils
        integer original_unit_fils
        float est_weight_kg
    }
    order_status_history {
        integer id PK
        integer order_id FK
        string from_status
        string to_status
        integer actor_id FK
        string note
        datetime created_at
    }
    payments {
        integer id PK
        integer order_id FK
        string provider
        string provider_ref
        string method
        integer amount_fils
        string status
        string idempotency_key
        json raw
        datetime created_at
        datetime updated_at
    }
    pickup_codes {
        integer id PK
        integer order_id FK
        string pin
        string qr_token
        datetime redeemed_at
        integer redeemed_by FK
        integer failed_attempts
    }
    price_history {
        integer id PK
        integer listing_id FK
        integer price_fils
        string source
        integer changed_by FK
        datetime created_at
    }
    product_recalls {
        integer id PK
        integer merchant_id FK
        integer listing_id FK
        text reason
        integer affected_orders
        integer created_by FK
        datetime created_at
    }
    reviews {
        integer id PK
        integer order_id FK
        integer user_id FK
        integer merchant_id FK
        integer rating
        text comment
        boolean is_hidden
        datetime created_at
    }
    support_tickets {
        integer id PK
        integer user_id FK
        integer order_id FK
        string kind
        string subject
        text body
        string status
        integer assigned_to FK
        datetime created_at
    }
    donation_collections {
        integer id PK
        integer donation_id FK
        integer collected_qty
        integer confirmed_by FK
        datetime collected_at
    }
    refunds {
        integer id PK
        integer order_id FK
        integer payment_id FK
        integer amount_fils
        string reason
        string status
        integer created_by FK
        datetime created_at
    }
    sustainability_metrics {
        integer id PK
        integer order_id FK
        integer donation_id FK
        integer user_id FK
        integer merchant_id FK
        integer governorate_id FK
        integer meals
        float weight_kg
        float co2e_kg
        integer money_saved_fils
        integer revenue_recovered_fils
        string factor_version
        datetime recorded_at
    }
```
