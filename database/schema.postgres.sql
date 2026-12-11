-- FoodSave Kuwait schema (postgres). Generated from backend/app/models.py — do not edit by hand.
-- Money columns are INTEGER fils (1 KWD = 1000 fils). Timestamps are UTC.

CREATE TABLE application_settings (
	key VARCHAR(80) NOT NULL, 
	value JSON NOT NULL, 
	PRIMARY KEY (key)
);

CREATE TABLE categories (
	id SERIAL NOT NULL, 
	slug VARCHAR(40) NOT NULL, 
	name_en VARCHAR(80) NOT NULL, 
	name_ar VARCHAR(80) NOT NULL, 
	icon VARCHAR(10) NOT NULL, 
	parent_id INTEGER, 
	sort INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug), 
	FOREIGN KEY(parent_id) REFERENCES categories (id)
);

CREATE TABLE coupons (
	id SERIAL NOT NULL, 
	code VARCHAR(30) NOT NULL, 
	kind VARCHAR(10) NOT NULL, 
	value INTEGER NOT NULL, 
	max_discount_fils INTEGER, 
	min_order_fils INTEGER NOT NULL, 
	max_uses INTEGER, 
	used_count INTEGER NOT NULL, 
	per_user_limit INTEGER NOT NULL, 
	starts_at TIMESTAMP WITHOUT TIME ZONE, 
	ends_at TIMESTAMP WITHOUT TIME ZONE, 
	is_active BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);

CREATE TABLE governorates (
	id SERIAL NOT NULL, 
	slug VARCHAR(40) NOT NULL, 
	name_en VARCHAR(80) NOT NULL, 
	name_ar VARCHAR(80) NOT NULL, 
	lat FLOAT NOT NULL, 
	lng FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug)
);

CREATE TABLE otp_verifications (
	id SERIAL NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	code_hash VARCHAR(64) NOT NULL, 
	purpose VARCHAR(20) NOT NULL, 
	attempts INTEGER NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	consumed_at TIMESTAMP WITHOUT TIME ZONE, 
	ip VARCHAR(45), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_otp_verifications_phone ON otp_verifications (phone);

CREATE TABLE permissions (
	id SERIAL NOT NULL, 
	slug VARCHAR(80) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug)
);

CREATE TABLE promotions (
	id SERIAL NOT NULL, 
	title_en VARCHAR(150) NOT NULL, 
	title_ar VARCHAR(150) NOT NULL, 
	subtitle_en VARCHAR(200) NOT NULL, 
	subtitle_ar VARCHAR(200) NOT NULL, 
	image_url VARCHAR(500), 
	link VARCHAR(300), 
	is_sponsored BOOLEAN NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	sort INTEGER NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE roles (
	id SERIAL NOT NULL, 
	slug VARCHAR(40) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug)
);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	email VARCHAR(190), 
	phone VARCHAR(20), 
	password_hash VARCHAR(255), 
	role VARCHAR(30) NOT NULL, 
	locale VARCHAR(5) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	phone_verified_at TIMESTAMP WITHOUT TIME ZONE, 
	email_verified_at TIMESTAMP WITHOUT TIME ZONE, 
	privacy_consent_at TIMESTAMP WITHOUT TIME ZONE, 
	mfa_enabled BOOLEAN NOT NULL, 
	referral_code VARCHAR(16), 
	is_demo BOOLEAN NOT NULL, 
	deleted_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email), 
	UNIQUE (phone), 
	UNIQUE (referral_code)
);

CREATE INDEX ix_users_role ON users (role);

CREATE TABLE webhook_events (
	id SERIAL NOT NULL, 
	provider VARCHAR(20) NOT NULL, 
	event_id VARCHAR(80) NOT NULL, 
	payload JSON NOT NULL, 
	processed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (provider, event_id)
);

CREATE TABLE ai_usage (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	feature VARCHAR(30) NOT NULL, 
	engine VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_ai_usage_user_id ON ai_usage (user_id);

CREATE TABLE api_tokens (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	last_used_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (token_hash)
);

CREATE INDEX ix_api_tokens_user_id ON api_tokens (user_id);

CREATE TABLE areas (
	id SERIAL NOT NULL, 
	governorate_id INTEGER NOT NULL, 
	name_en VARCHAR(80) NOT NULL, 
	name_ar VARCHAR(80) NOT NULL, 
	lat FLOAT NOT NULL, 
	lng FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(governorate_id) REFERENCES governorates (id)
);

CREATE INDEX ix_areas_governorate_id ON areas (governorate_id);

CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	actor_id INTEGER, 
	action VARCHAR(60) NOT NULL, 
	entity VARCHAR(40) NOT NULL, 
	entity_id INTEGER, 
	meta JSON NOT NULL, 
	ip VARCHAR(45), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(actor_id) REFERENCES users (id)
);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

CREATE INDEX ix_audit_logs_actor_id ON audit_logs (actor_id);

CREATE TABLE carts (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE charities (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	name_en VARCHAR(150) NOT NULL, 
	name_ar VARCHAR(150) NOT NULL, 
	license_number VARCHAR(40) NOT NULL, 
	contact_phone VARCHAR(20) NOT NULL, 
	governorate_id INTEGER, 
	status VARCHAR(20) NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(governorate_id) REFERENCES governorates (id)
);

CREATE TABLE device_tokens (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	token VARCHAR(255) NOT NULL, 
	platform VARCHAR(10) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	UNIQUE (token)
);

CREATE INDEX ix_device_tokens_user_id ON device_tokens (user_id);

CREATE TABLE merchants (
	id SERIAL NOT NULL, 
	owner_id INTEGER NOT NULL, 
	name_en VARCHAR(150) NOT NULL, 
	name_ar VARCHAR(150) NOT NULL, 
	category VARCHAR(30) NOT NULL, 
	commercial_registration VARCHAR(40) NOT NULL, 
	food_license_number VARCHAR(40) NOT NULL, 
	representative_name VARCHAR(120) NOT NULL, 
	email VARCHAR(190) NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	logo_url VARCHAR(500), 
	cover_url VARCHAR(500), 
	status VARCHAR(20) NOT NULL, 
	rejection_reason TEXT, 
	commission_bps INTEGER, 
	settlement_iban VARCHAR(40), 
	agreement_accepted_at TIMESTAMP WITHOUT TIME ZONE, 
	safety_declared_at TIMESTAMP WITHOUT TIME ZONE, 
	verified_at TIMESTAMP WITHOUT TIME ZONE, 
	verified_by INTEGER, 
	rating_avg FLOAT NOT NULL, 
	rating_count INTEGER NOT NULL, 
	is_featured BOOLEAN NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id), 
	FOREIGN KEY(verified_by) REFERENCES users (id)
);

CREATE INDEX ix_merchants_owner_id ON merchants (owner_id);

CREATE INDEX ix_merchants_status ON merchants (status);

CREATE INDEX ix_merchants_category ON merchants (category);

CREATE TABLE notification_preferences (
	user_id INTEGER NOT NULL, 
	push_enabled BOOLEAN NOT NULL, 
	email_enabled BOOLEAN NOT NULL, 
	sms_enabled BOOLEAN NOT NULL, 
	nearby_alerts BOOLEAN NOT NULL, 
	nearby_radius_km FLOAT NOT NULL, 
	favorite_merchant_alerts BOOLEAN NOT NULL, 
	categories JSON NOT NULL, 
	price_threshold_fils INTEGER, 
	max_per_day INTEGER NOT NULL, 
	quiet_start VARCHAR(5) NOT NULL, 
	quiet_end VARCHAR(5) NOT NULL, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE notifications (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	kind VARCHAR(40) NOT NULL, 
	title_en VARCHAR(200) NOT NULL, 
	title_ar VARCHAR(200) NOT NULL, 
	body_en TEXT NOT NULL, 
	body_ar TEXT NOT NULL, 
	data JSON NOT NULL, 
	read_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE push_logs (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	channel VARCHAR(10) NOT NULL, 
	payload JSON NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	marketing BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_push_logs_user_id ON push_logs (user_id);

CREATE TABLE referrals (
	id SERIAL NOT NULL, 
	referrer_id INTEGER NOT NULL, 
	referee_id INTEGER NOT NULL, 
	rewarded_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(referrer_id) REFERENCES users (id), 
	UNIQUE (referee_id), 
	FOREIGN KEY(referee_id) REFERENCES users (id)
);

CREATE INDEX ix_referrals_referrer_id ON referrals (referrer_id);

CREATE TABLE role_permissions (
	role_id INTEGER NOT NULL, 
	permission_id INTEGER NOT NULL, 
	PRIMARY KEY (role_id, permission_id), 
	FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE CASCADE, 
	FOREIGN KEY(permission_id) REFERENCES permissions (id) ON DELETE CASCADE
);

CREATE TABLE user_profiles (
	user_id INTEGER NOT NULL, 
	dietary JSON NOT NULL, 
	favorite_categories JSON NOT NULL, 
	budget_fils INTEGER, 
	lat FLOAT, 
	lng FLOAT, 
	personalization_consent BOOLEAN NOT NULL, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE addresses (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	label VARCHAR(30) NOT NULL, 
	governorate_id INTEGER, 
	area_id INTEGER, 
	block VARCHAR(10), 
	street VARCHAR(80), 
	avenue VARCHAR(40), 
	building VARCHAR(40), 
	floor VARCHAR(10), 
	paci_number VARCHAR(20), 
	lat FLOAT, 
	lng FLOAT, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(governorate_id) REFERENCES governorates (id), 
	FOREIGN KEY(area_id) REFERENCES areas (id)
);

CREATE INDEX ix_addresses_user_id ON addresses (user_id);

CREATE TABLE ai_predictions (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	category_slug VARCHAR(40), 
	target_date VARCHAR(10) NOT NULL, 
	predicted_units FLOAT NOT NULL, 
	lower FLOAT NOT NULL, 
	upper FLOAT NOT NULL, 
	method VARCHAR(40) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id)
);

CREATE INDEX ix_ai_predictions_merchant_id ON ai_predictions (merchant_id);

CREATE TABLE directory_records (
	id SERIAL NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	category VARCHAR(30) NOT NULL, 
	governorate VARCHAR(40), 
	area VARCHAR(80), 
	source VARCHAR(60) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	claimed_merchant_id INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(claimed_merchant_id) REFERENCES merchants (id)
);

CREATE INDEX ix_directory_records_name ON directory_records (name);

CREATE TABLE merchant_branches (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	name_en VARCHAR(150) NOT NULL, 
	name_ar VARCHAR(150) NOT NULL, 
	governorate_id INTEGER NOT NULL, 
	area_id INTEGER, 
	block VARCHAR(10), 
	street VARCHAR(80), 
	building VARCHAR(40), 
	lat FLOAT NOT NULL, 
	lng FLOAT NOT NULL, 
	phone VARCHAR(20), 
	collection_instructions TEXT, 
	is_active BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id) ON DELETE CASCADE, 
	FOREIGN KEY(governorate_id) REFERENCES governorates (id), 
	FOREIGN KEY(area_id) REFERENCES areas (id)
);

CREATE INDEX ix_merchant_branches_merchant_id ON merchant_branches (merchant_id);

CREATE INDEX ix_branch_geo ON merchant_branches (lat, lng);

CREATE INDEX ix_merchant_branches_governorate_id ON merchant_branches (governorate_id);

CREATE TABLE merchant_documents (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	doc_type VARCHAR(40) NOT NULL, 
	file_path VARCHAR(500) NOT NULL, 
	original_name VARCHAR(255) NOT NULL, 
	mime VARCHAR(80) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id) ON DELETE CASCADE
);

CREATE INDEX ix_merchant_documents_merchant_id ON merchant_documents (merchant_id);

CREATE TABLE sales_history (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	day VARCHAR(10) NOT NULL, 
	category_slug VARCHAR(40) NOT NULL, 
	units_prepared INTEGER NOT NULL, 
	units_sold INTEGER NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (merchant_id, day, category_slug), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id) ON DELETE CASCADE
);

CREATE INDEX ix_sales_history_merchant_id ON sales_history (merchant_id);

CREATE TABLE settlements (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	period_start TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	period_end TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	orders_count INTEGER NOT NULL, 
	gross_fils INTEGER NOT NULL, 
	commission_fils INTEGER NOT NULL, 
	refunds_fils INTEGER NOT NULL, 
	net_fils INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id)
);

CREATE INDEX ix_settlements_merchant_id ON settlements (merchant_id);

CREATE TABLE merchant_operating_hours (
	id SERIAL NOT NULL, 
	branch_id INTEGER NOT NULL, 
	weekday INTEGER NOT NULL, 
	opens VARCHAR(5) NOT NULL, 
	closes VARCHAR(5) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(branch_id) REFERENCES merchant_branches (id) ON DELETE CASCADE
);

CREATE INDEX ix_merchant_operating_hours_branch_id ON merchant_operating_hours (branch_id);

CREATE TABLE merchant_staff (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	staff_role VARCHAR(20) NOT NULL, 
	branch_id INTEGER, 
	PRIMARY KEY (id), 
	UNIQUE (merchant_id, user_id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id) ON DELETE CASCADE, 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(branch_id) REFERENCES merchant_branches (id)
);

CREATE INDEX ix_merchant_staff_user_id ON merchant_staff (user_id);

CREATE INDEX ix_merchant_staff_merchant_id ON merchant_staff (merchant_id);

CREATE TABLE orders (
	id SERIAL NOT NULL, 
	code VARCHAR(20) NOT NULL, 
	user_id INTEGER NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	branch_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	subtotal_fils INTEGER NOT NULL, 
	discount_fils INTEGER NOT NULL, 
	total_fils INTEGER NOT NULL, 
	savings_fils INTEGER NOT NULL, 
	commission_fils INTEGER NOT NULL, 
	coupon_id INTEGER, 
	payment_method VARCHAR(20) NOT NULL, 
	idempotency_key VARCHAR(80) NOT NULL, 
	pickup_deadline TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	paid_at TIMESTAMP WITHOUT TIME ZONE, 
	collected_at TIMESTAMP WITHOUT TIME ZONE, 
	cancelled_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id), 
	FOREIGN KEY(branch_id) REFERENCES merchant_branches (id), 
	FOREIGN KEY(coupon_id) REFERENCES coupons (id), 
	UNIQUE (idempotency_key)
);

CREATE INDEX ix_orders_merchant_id ON orders (merchant_id);

CREATE INDEX ix_orders_status ON orders (status);

CREATE INDEX ix_orders_user_id ON orders (user_id);

CREATE TABLE surplus_listings (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	branch_id INTEGER NOT NULL, 
	category_id INTEGER NOT NULL, 
	title_en VARCHAR(150) NOT NULL, 
	title_ar VARCHAR(150) NOT NULL, 
	description_en TEXT NOT NULL, 
	description_ar TEXT NOT NULL, 
	listing_type VARCHAR(20) NOT NULL, 
	original_price_fils INTEGER NOT NULL, 
	price_fils INTEGER NOT NULL, 
	min_price_fils INTEGER NOT NULL, 
	quantity_total INTEGER NOT NULL, 
	quantity_available INTEGER NOT NULL, 
	est_weight_kg FLOAT NOT NULL, 
	pickup_start TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	pickup_end TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	safe_until TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	prepared_at TIMESTAMP WITHOUT TIME ZONE, 
	date_label_type VARCHAR(20) NOT NULL, 
	date_label_value TIMESTAMP WITHOUT TIME ZONE, 
	storage VARCHAR(20) NOT NULL, 
	storage_instructions TEXT NOT NULL, 
	ingredients TEXT NOT NULL, 
	allergens_declared BOOLEAN NOT NULL, 
	dietary JSON NOT NULL, 
	donation_eligible BOOLEAN NOT NULL, 
	safety_confirmed_at TIMESTAMP WITHOUT TIME ZONE, 
	safety_confirmed_by INTEGER, 
	status VARCHAR(20) NOT NULL, 
	status_reason VARCHAR(200), 
	is_flash BOOLEAN NOT NULL, 
	image_url VARCHAR(500), 
	publish_at TIMESTAMP WITHOUT TIME ZONE, 
	published_at TIMESTAMP WITHOUT TIME ZONE, 
	is_demo BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_qty_nonneg CHECK (quantity_available >= 0), 
	CONSTRAINT ck_price_nonneg CHECK (price_fils >= 0), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id) ON DELETE CASCADE, 
	FOREIGN KEY(branch_id) REFERENCES merchant_branches (id), 
	FOREIGN KEY(category_id) REFERENCES categories (id), 
	FOREIGN KEY(safety_confirmed_by) REFERENCES users (id)
);

CREATE INDEX ix_listing_status_end ON surplus_listings (status, pickup_end);

CREATE INDEX ix_surplus_listings_branch_id ON surplus_listings (branch_id);

CREATE INDEX ix_surplus_listings_status ON surplus_listings (status);

CREATE INDEX ix_surplus_listings_category_id ON surplus_listings (category_id);

CREATE INDEX ix_surplus_listings_merchant_id ON surplus_listings (merchant_id);

CREATE INDEX ix_surplus_listings_pickup_end ON surplus_listings (pickup_end);

CREATE TABLE ai_recommendations (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	listing_id INTEGER, 
	kind VARCHAR(30) NOT NULL, 
	payload JSON NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	decided_by INTEGER, 
	decided_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id), 
	FOREIGN KEY(decided_by) REFERENCES users (id)
);

CREATE INDEX ix_ai_recommendations_merchant_id ON ai_recommendations (merchant_id);

CREATE TABLE cart_items (
	id SERIAL NOT NULL, 
	cart_id INTEGER NOT NULL, 
	listing_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (cart_id, listing_id), 
	FOREIGN KEY(cart_id) REFERENCES carts (id) ON DELETE CASCADE, 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id) ON DELETE CASCADE
);

CREATE INDEX ix_cart_items_cart_id ON cart_items (cart_id);

CREATE TABLE donations (
	id SERIAL NOT NULL, 
	listing_id INTEGER NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	charity_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	pickup_at TIMESTAMP WITHOUT TIME ZONE, 
	safety_ack_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id), 
	FOREIGN KEY(charity_id) REFERENCES charities (id)
);

CREATE INDEX ix_donations_listing_id ON donations (listing_id);

CREATE INDEX ix_donations_charity_id ON donations (charity_id);

CREATE INDEX ix_donations_merchant_id ON donations (merchant_id);

CREATE TABLE favorites (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	merchant_id INTEGER, 
	listing_id INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id, merchant_id, listing_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id) ON DELETE CASCADE, 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id) ON DELETE CASCADE
);

CREATE INDEX ix_favorites_user_id ON favorites (user_id);

CREATE TABLE food_safety_reports (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	listing_id INTEGER NOT NULL, 
	order_id INTEGER, 
	reason VARCHAR(40) NOT NULL, 
	details TEXT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	resolution TEXT, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id)
);

CREATE INDEX ix_food_safety_reports_listing_id ON food_safety_reports (listing_id);

CREATE TABLE inventory_reservations (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	listing_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	order_id INTEGER, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id)
);

CREATE INDEX ix_inventory_reservations_status ON inventory_reservations (status);

CREATE INDEX ix_inventory_reservations_expires_at ON inventory_reservations (expires_at);

CREATE INDEX ix_inventory_reservations_listing_id ON inventory_reservations (listing_id);

CREATE INDEX ix_inventory_reservations_user_id ON inventory_reservations (user_id);

CREATE TABLE inventory_transactions (
	id SERIAL NOT NULL, 
	listing_id INTEGER NOT NULL, 
	delta INTEGER NOT NULL, 
	reason VARCHAR(30) NOT NULL, 
	ref VARCHAR(60), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id) ON DELETE CASCADE
);

CREATE INDEX ix_inventory_transactions_listing_id ON inventory_transactions (listing_id);

CREATE TABLE listing_allergens (
	listing_id INTEGER NOT NULL, 
	allergen VARCHAR(20) NOT NULL, 
	PRIMARY KEY (listing_id, allergen), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id) ON DELETE CASCADE
);

CREATE TABLE listing_images (
	id SERIAL NOT NULL, 
	listing_id INTEGER NOT NULL, 
	url VARCHAR(500) NOT NULL, 
	sort INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id) ON DELETE CASCADE
);

CREATE INDEX ix_listing_images_listing_id ON listing_images (listing_id);

CREATE TABLE loyalty_points (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	points INTEGER NOT NULL, 
	reason VARCHAR(40) NOT NULL, 
	order_id INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_points_once UNIQUE (user_id, reason, order_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(order_id) REFERENCES orders (id)
);

CREATE INDEX ix_loyalty_points_user_id ON loyalty_points (user_id);

CREATE TABLE order_items (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	listing_id INTEGER NOT NULL, 
	title_en VARCHAR(150) NOT NULL, 
	title_ar VARCHAR(150) NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price_fils INTEGER NOT NULL, 
	original_unit_fils INTEGER NOT NULL, 
	est_weight_kg FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id)
);

CREATE INDEX ix_order_items_order_id ON order_items (order_id);

CREATE TABLE order_status_history (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	from_status VARCHAR(20), 
	to_status VARCHAR(20) NOT NULL, 
	actor_id INTEGER, 
	note VARCHAR(255), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(actor_id) REFERENCES users (id)
);

CREATE INDEX ix_order_status_history_order_id ON order_status_history (order_id);

CREATE TABLE payments (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	provider VARCHAR(20) NOT NULL, 
	provider_ref VARCHAR(80) NOT NULL, 
	method VARCHAR(20) NOT NULL, 
	amount_fils INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	idempotency_key VARCHAR(80) NOT NULL, 
	raw JSON NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	UNIQUE (provider_ref), 
	UNIQUE (idempotency_key)
);

CREATE INDEX ix_payments_order_id ON payments (order_id);

CREATE TABLE pickup_codes (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	pin VARCHAR(6) NOT NULL, 
	qr_token VARCHAR(64) NOT NULL, 
	redeemed_at TIMESTAMP WITHOUT TIME ZONE, 
	redeemed_by INTEGER, 
	failed_attempts INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (order_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	UNIQUE (qr_token), 
	FOREIGN KEY(redeemed_by) REFERENCES users (id)
);

CREATE TABLE price_history (
	id SERIAL NOT NULL, 
	listing_id INTEGER NOT NULL, 
	price_fils INTEGER NOT NULL, 
	source VARCHAR(20) NOT NULL, 
	changed_by INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id) ON DELETE CASCADE, 
	FOREIGN KEY(changed_by) REFERENCES users (id)
);

CREATE INDEX ix_price_history_listing_id ON price_history (listing_id);

CREATE TABLE product_recalls (
	id SERIAL NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	listing_id INTEGER, 
	reason TEXT NOT NULL, 
	affected_orders INTEGER NOT NULL, 
	created_by INTEGER NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id), 
	FOREIGN KEY(listing_id) REFERENCES surplus_listings (id), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE INDEX ix_product_recalls_merchant_id ON product_recalls (merchant_id);

CREATE TABLE reviews (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	merchant_id INTEGER NOT NULL, 
	rating INTEGER NOT NULL, 
	comment TEXT NOT NULL, 
	is_hidden BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_rating CHECK (rating BETWEEN 1 AND 5), 
	UNIQUE (order_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id)
);

CREATE INDEX ix_reviews_merchant_id ON reviews (merchant_id);

CREATE TABLE support_tickets (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	order_id INTEGER, 
	kind VARCHAR(20) NOT NULL, 
	subject VARCHAR(200) NOT NULL, 
	body TEXT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	assigned_to INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(assigned_to) REFERENCES users (id)
);

CREATE INDEX ix_support_tickets_user_id ON support_tickets (user_id);

CREATE TABLE donation_collections (
	id SERIAL NOT NULL, 
	donation_id INTEGER NOT NULL, 
	collected_qty INTEGER NOT NULL, 
	confirmed_by INTEGER NOT NULL, 
	collected_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (donation_id), 
	FOREIGN KEY(donation_id) REFERENCES donations (id) ON DELETE CASCADE, 
	FOREIGN KEY(confirmed_by) REFERENCES users (id)
);

CREATE TABLE refunds (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	payment_id INTEGER, 
	amount_fils INTEGER NOT NULL, 
	reason VARCHAR(255) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_by INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(payment_id) REFERENCES payments (id), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE INDEX ix_refunds_order_id ON refunds (order_id);

CREATE TABLE sustainability_metrics (
	id SERIAL NOT NULL, 
	order_id INTEGER, 
	donation_id INTEGER, 
	user_id INTEGER, 
	merchant_id INTEGER NOT NULL, 
	governorate_id INTEGER, 
	meals INTEGER NOT NULL, 
	weight_kg FLOAT NOT NULL, 
	co2e_kg FLOAT NOT NULL, 
	money_saved_fils INTEGER NOT NULL, 
	revenue_recovered_fils INTEGER NOT NULL, 
	factor_version VARCHAR(20) NOT NULL, 
	recorded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (order_id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	UNIQUE (donation_id), 
	FOREIGN KEY(donation_id) REFERENCES donations (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(merchant_id) REFERENCES merchants (id), 
	FOREIGN KEY(governorate_id) REFERENCES governorates (id)
);

CREATE INDEX ix_sustainability_metrics_merchant_id ON sustainability_metrics (merchant_id);

CREATE INDEX ix_sustainability_metrics_user_id ON sustainability_metrics (user_id);
