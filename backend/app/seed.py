"""Demo data seeder. Every merchant, listing and order created here is FICTIONAL and flagged `is_demo`.
No real business is represented as a partner.

Usage (from backend/):
    python -m app.seed            # create tables + seed (idempotent: skips if already seeded)
    python -m app.seed --fresh    # drop everything and reseed
    python -m app.seed --refresh-listings   # move demo pickup windows to "now" so offers are live again
"""
from __future__ import annotations

import random
import secrets
import sys
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Base, SessionLocal, engine
from .models import (
    ApplicationSetting, Area, Category, Charity, Coupon, Favorite, Governorate, ListingAllergen, Merchant,
    MerchantBranch, MerchantOperatingHours, Order, OrderItem, OrderStatusHistory, Permission, PickupCode, Promotion,
    Role, RolePermission, SalesHistory, SurplusListing, User, UserProfile, DirectoryRecord,
)
from .security import ROLE_PERMISSIONS, hash_password
from .services.engagement import award_points, prefs_for, record_order_impact
from .utils import KUWAIT_TZ, utcnow

DEMO_PASSWORD = "Demo@12345"

GOVERNORATES = [
    ("capital", "Capital", "العاصمة", 29.3759, 47.9774),
    ("hawalli", "Hawalli", "حولي", 29.3330, 48.0280),
    ("farwaniya", "Farwaniya", "الفروانية", 29.2775, 47.9590),
    ("ahmadi", "Ahmadi", "الأحمدي", 29.0769, 48.0839),
    ("jahra", "Jahra", "الجهراء", 29.3375, 47.6581),
    ("mubarak_al_kabeer", "Mubarak Al-Kabeer", "مبارك الكبير", 29.1869, 48.0950),
]
AREAS = {  # approximate centroids
    "capital": [("Kuwait City", "مدينة الكويت", 29.3697, 47.9783), ("Sharq", "شرق", 29.3830, 47.9930),
                ("Shuwaikh", "الشويخ", 29.3440, 47.9400), ("Dasman", "دسمان", 29.3890, 48.0010)],
    "hawalli": [("Hawalli", "حولي", 29.3375, 48.0013), ("Salmiya", "السالمية", 29.3339, 48.0761),
                ("Jabriya", "الجابرية", 29.3216, 48.0233), ("Rumaithiya", "الرميثية", 29.3120, 48.0760),
                ("Mishref", "مشرف", 29.2730, 48.0590)],
    "farwaniya": [("Farwaniya", "الفروانية", 29.2775, 47.9590), ("Khaitan", "خيطان", 29.2887, 47.9748),
                  ("Jleeb Al-Shuyoukh", "جليب الشيوخ", 29.2590, 47.9330)],
    "ahmadi": [("Fahaheel", "الفحيحيل", 29.0825, 48.1300), ("Mangaf", "المنقف", 29.0960, 48.1320),
               ("Ahmadi", "الأحمدي", 29.0769, 48.0839)],
    "jahra": [("Jahra", "الجهراء", 29.3375, 47.6581), ("Saad Al-Abdullah", "سعد العبدالله", 29.3200, 47.6900)],
    "mubarak_al_kabeer": [("Sabah Al-Salem", "صباح السالم", 29.2600, 48.0700),
                          ("Mubarak Al-Kabeer", "مبارك الكبير", 29.1869, 48.0950),
                          ("Qurain", "القرين", 29.2000, 48.0700)],
}
CATEGORIES = [
    ("meals", "Restaurant meals", "وجبات المطاعم", "🍽", 1), ("fast_food", "Fast food & chicken", "وجبات سريعة ودجاج", "🍗", 2),
    ("rice_machboos", "Rice & machboos", "رز ومجبوس", "🍛", 3), ("shawarma_grills", "Shawarma & grills", "شاورما ومشاوي", "🥙", 4),
    ("pizza", "Pizza", "بيتزا", "🍕", 5), ("bakery", "Bakery & bread", "مخبوزات وخبز", "🥐", 6),
    ("desserts", "Cakes & desserts", "كيك وحلويات", "🍰", 7), ("produce", "Fruits & vegetables", "فواكه وخضار", "🥬", 8),
    ("dairy", "Dairy", "ألبان", "🥛", 9), ("grocery", "Packaged groceries", "بقالة معلبة", "🛒", 10),
    ("hotel_catering", "Hotel & catering", "فنادق وتموين", "🏨", 11),
]

# (name_en, name_ar, category, governorate, area, rating, featured)
MERCHANTS = [
    ("Al Bahar Bakery (Demo)", "مخبز البحر (تجريبي)", "bakery", "hawalli", "Salmiya", 4.8, True),
    ("Machboos House (Demo)", "بيت المجبوس (تجريبي)", "restaurant", "capital", "Sharq", 4.7, True),
    ("Green Basket Market (Demo)", "سوق السلة الخضراء (تجريبي)", "supermarket", "hawalli", "Jabriya", 4.5, False),
    ("Salmiya Shawarma Co. (Demo)", "شاورما السالمية (تجريبي)", "restaurant", "hawalli", "Salmiya", 4.6, False),
    ("Golden Crust Pizza (Demo)", "بيتزا القشرة الذهبية (تجريبي)", "restaurant", "farwaniya", "Khaitan", 4.3, False),
    ("Gulf Pearl Hotel Kitchen (Demo)", "مطبخ فندق لؤلؤة الخليج (تجريبي)", "hotel", "capital", "Dasman", 4.9, True),
    ("Dasman Sweets (Demo)", "حلويات دسمان (تجريبي)", "bakery", "capital", "Kuwait City", 4.7, False),
    ("FreshCo-op Hypermarket (Demo)", "هايبر الجمعية الطازجة (تجريبي)", "hypermarket", "ahmadi", "Fahaheel", 4.4, False),
    ("Crispy Wings (Demo)", "أجنحة مقرمشة (تجريبي)", "restaurant", "jahra", "Jahra", 4.2, False),
    ("Qurain Café & Kitchen (Demo)", "مقهى ومطبخ القرين (تجريبي)", "cafe", "mubarak_al_kabeer", "Qurain", 4.5, False),
]

# merchant index, cat, title_en, title_ar, type, original KWD, price KWD, qty, weight, start_offset_h, dur_h, allergens, dietary, storage
LISTINGS = [
    (0, "bakery", "Bakery Surprise Bag", "كيس مفاجآت المخبز", "surprise_bag", 4.500, 1.500, 8, 1.2, -1, 3, ["gluten", "milk", "eggs"], ["vegetarian", "halal"], "ambient"),
    (0, "bakery", "Fresh Arabic Bread Bundle (10 pcs)", "رزمة خبز عربي طازج (١٠ قطع)", "single", 1.000, 0.350, 15, 0.8, 0, 4, ["gluten"], ["vegan", "vegetarian", "halal"], "ambient"),
    (0, "bakery", "Butter Croissant Box (6)", "علبة كرواسون بالزبدة (٦)", "single", 3.000, 1.000, 6, 0.5, -1, 2, ["gluten", "milk", "eggs"], ["vegetarian", "halal"], "ambient"),
    (1, "rice_machboos", "Chicken Machboos Family Tray", "صينية مجبوس دجاج عائلية", "family_meal", 9.000, 3.500, 5, 2.5, 0, 3, [], ["halal"], "hot_held"),
    (1, "rice_machboos", "Lamb Machboos Plate", "طبق مجبوس لحم", "single", 4.500, 1.750, 7, 0.6, 0, 3, [], ["halal"], "hot_held"),
    (1, "meals", "Restaurant Rescue Bag", "كيس إنقاذ المطعم", "rescue_bag", 6.000, 2.000, 6, 1.0, 0, 3, ["milk"], ["halal"], "hot_held"),
    (2, "produce", "Fruit & Veg Rescue Box", "صندوق إنقاذ الفواكه والخضار", "produce_box", 5.000, 1.750, 10, 4.0, -2, 8, [], ["vegan", "vegetarian", "halal"], "ambient"),
    (2, "dairy", "Laban & Yogurt Pack (near best-before)", "باقة لبن وزبادي (قريبة من التاريخ)", "grocery_bundle", 2.400, 0.900, 12, 1.5, -2, 8, ["milk"], ["vegetarian", "halal"], "chilled"),
    (2, "grocery", "Pantry Grocery Bundle", "باقة بقالة للمخزن", "grocery_bundle", 7.000, 3.000, 6, 3.0, -2, 10, ["gluten", "soy"], ["halal"], "ambient"),
    (3, "shawarma_grills", "Chicken Shawarma Combo x2", "كومبو شاورما دجاج ×٢", "single", 3.200, 1.200, 10, 0.8, 0, 3, ["gluten", "sesame"], ["halal"], "hot_held"),
    (3, "shawarma_grills", "Mixed Grill Platter", "طبق مشاوي مشكلة", "family_meal", 8.500, 3.250, 4, 1.8, 0, 3, [], ["halal"], "hot_held"),
    (4, "pizza", "Large Margherita Pizza", "بيتزا مارغريتا كبيرة", "single", 3.500, 1.250, 6, 0.9, 0, 2, ["gluten", "milk"], ["vegetarian", "halal"], "hot_held"),
    (4, "pizza", "Pizza Party Box (3 mediums)", "صندوق حفلة بيتزا (٣ وسط)", "family_meal", 8.000, 3.000, 3, 2.2, 0, 2, ["gluten", "milk"], ["halal"], "hot_held"),
    (5, "hotel_catering", "Hotel Breakfast Buffet Box (sealed, chilled)", "صندوق إفطار الفندق (مغلف ومبرد)", "rescue_bag", 12.000, 4.000, 5, 1.5, -1, 4, ["gluten", "milk", "eggs"], ["halal"], "chilled"),
    (5, "desserts", "Patisserie Selection", "تشكيلة حلويات فاخرة", "single", 7.500, 2.500, 6, 0.7, -1, 4, ["gluten", "milk", "eggs", "nuts"], ["vegetarian", "halal"], "chilled"),
    (6, "desserts", "Kunafa Tray", "صينية كنافة", "single", 5.000, 2.000, 4, 1.0, 0, 3, ["gluten", "milk", "nuts"], ["vegetarian", "halal"], "ambient"),
    (6, "desserts", "Date Maamoul Box", "علبة معمول تمر", "single", 4.000, 1.500, 8, 0.6, 0, 5, ["gluten", "milk"], ["vegetarian", "halal"], "ambient"),
    (7, "produce", "Mega Veg Box", "صندوق خضار كبير", "produce_box", 6.500, 2.250, 12, 5.0, -2, 9, [], ["vegan", "vegetarian", "halal"], "ambient"),
    (7, "grocery", "Family Grocery Saver Bundle", "باقة التوفير العائلية", "grocery_bundle", 10.000, 4.500, 8, 4.0, -2, 9, ["gluten", "milk"], ["halal"], "ambient"),
    (8, "fast_food", "Crispy Chicken Bucket (8 pcs)", "سطل دجاج مقرمش (٨ قطع)", "family_meal", 6.500, 2.500, 5, 1.6, 0, 2, ["gluten"], ["halal"], "hot_held"),
    (8, "fast_food", "Spicy Chicken Burger Meal", "وجبة برجر دجاج حار", "single", 2.750, 1.000, 9, 0.5, 0, 2, ["gluten", "eggs", "sesame"], ["halal"], "hot_held"),
    (9, "meals", "Healthy Veggie Bowl", "طبق خضار صحي", "single", 3.500, 1.250, 6, 0.5, 0, 3, ["sesame"], ["vegan", "vegetarian", "halal"], "chilled"),
    (9, "bakery", "Café Pastry Surprise Bag", "كيس مفاجآت معجنات المقهى", "surprise_bag", 4.000, 1.250, 7, 0.8, 0, 3, ["gluten", "milk", "eggs"], ["vegetarian", "halal"], "ambient"),
]
IMAGES = {"bakery": "bakery", "rice_machboos": "machboos", "meals": "rescue-bag", "produce": "produce",
          "dairy": "dairy", "grocery": "grocery", "shawarma_grills": "shawarma", "pizza": "pizza",
          "hotel_catering": "hotel", "desserts": "desserts", "fast_food": "chicken"}


def _img(cat: str, title: str) -> str:
    key = IMAGES.get(cat, "rescue-bag")
    t = title.lower()
    if "croissant" in t or "pastry" in t:
        key = "croissant"
    elif "bread" in t:
        key = "bread"
    elif "kunafa" in t:
        key = "kunafa"
    elif "burger" in t:
        key = "burger"
    elif "veggie bowl" in t:
        key = "bowl"
    elif "grill" in t:
        key = "grill"
    return f"/assets/food/{key}.jpg"


def _round_hour(dt: datetime) -> datetime:
    return dt.replace(minute=0, second=0, microsecond=0)


def seed(db: Session) -> None:
    if db.scalar(select(Governorate).limit(1)):
        print("Already seeded. Use --fresh to reset.")
        return
    rnd = random.Random(965)
    # roles & permissions
    perms = sorted({p for ps in ROLE_PERMISSIONS.values() for p in ps})
    pmap = {}
    for p in perms:
        obj = Permission(slug=p)
        db.add(obj)
        pmap[p] = obj
    db.flush()
    for slug, ps in ROLE_PERMISSIONS.items():
        r = Role(slug=slug, name=slug.replace("_", " ").title())
        db.add(r)
        db.flush()
        for p in ps:
            db.add(RolePermission(role_id=r.id, permission_id=pmap[p].id))

    govs, areas = {}, {}
    for slug, en, ar, lat, lng in GOVERNORATES:
        g = Governorate(slug=slug, name_en=en, name_ar=ar, lat=lat, lng=lng)
        db.add(g)
        db.flush()
        govs[slug] = g
        for aen, aar, alat, alng in AREAS[slug]:
            a = Area(governorate_id=g.id, name_en=aen, name_ar=aar, lat=alat, lng=alng)
            db.add(a)
            db.flush()
            areas[aen] = a
    cats = {}
    for slug, en, ar, icon, sort in CATEGORIES:
        c = Category(slug=slug, name_en=en, name_ar=ar, icon=icon, sort=sort)
        db.add(c)
        db.flush()
        cats[slug] = c

    def user(name, email, phone, role, locale="en"):
        u = User(name=name, email=email, phone=phone, role=role, locale=locale, password_hash=hash_password(DEMO_PASSWORD),
                 phone_verified_at=utcnow(), email_verified_at=utcnow(), privacy_consent_at=utcnow(), is_demo=True,
                 referral_code=secrets.token_hex(3).upper())
        db.add(u)
        db.flush()
        db.add(UserProfile(user_id=u.id, dietary=[], favorite_categories=[]))
        prefs_for(db, u.id)
        return u

    customer = user("Noor Al-Sabah (Demo)", "customer@demo.foodsave.kw", "+96550000001", "customer")
    customer.profile.lat, customer.profile.lng = 29.3375, 48.0013
    customer.profile.favorite_categories = ["bakery", "rice_machboos"]
    customer2 = user("Ahmad (Demo)", "customer2@demo.foodsave.kw", "+96550000002", "customer", "ar")
    customer2.profile.lat, customer2.profile.lng = 29.3339, 48.0761
    user("Admin (Demo)", "admin@demo.foodsave.kw", "+96550000009", "admin")
    user("Super Admin (Demo)", "superadmin@demo.foodsave.kw", "+96550000010", "super_admin")
    user("Support Agent (Demo)", "support@demo.foodsave.kw", "+96550000011", "support")
    ch_user = user("Kuwait Food Bank Volunteer (Demo)", "charity@demo.foodsave.kw", "+96550000012", "charity")
    db.add(Charity(user_id=ch_user.id, name_en="Community Food Aid (Demo)", name_ar="العون الغذائي المجتمعي (تجريبي)",
                   license_number="DEMO-CH-001", contact_phone="+96550000012", governorate_id=govs["capital"].id,
                   status="approved", is_demo=True))

    now = utcnow()
    merchants = []
    for i, (en, ar, cat, gov, area, rating, featured) in enumerate(MERCHANTS):
        owner = user(f"Owner of {en}", "merchant@demo.foodsave.kw" if i == 0 else f"merchant{i}@demo.foodsave.kw",
                     f"+9656000{i:04d}", "merchant")
        m = Merchant(owner_id=owner.id, name_en=en, name_ar=ar, category=cat, commercial_registration=f"DEMO-CR-{1000 + i}",
                     food_license_number=f"DEMO-FL-{2000 + i}", representative_name=owner.name, email=owner.email,
                     phone=owner.phone, status="approved", verified_at=now - timedelta(days=60 - i * 5),
                     agreement_accepted_at=now, safety_declared_at=now, rating_avg=rating,
                     rating_count=rnd.randint(25, 400), is_featured=featured, is_demo=True,
                     logo_url=f"/assets/logos/m{i}.svg")
        db.add(m)
        db.flush()
        a = areas[area]
        b = MerchantBranch(merchant_id=m.id, name_en=f"{en.replace(' (Demo)', '')} – {area}",
                           name_ar=f"{ar.replace(' (تجريبي)', '')} – {a.name_ar}", governorate_id=govs[gov].id,
                           area_id=a.id, block=str(rnd.randint(1, 12)), street=str(rnd.randint(1, 120)),
                           building=str(rnd.randint(1, 40)), lat=a.lat + rnd.uniform(-0.008, 0.008),
                           lng=a.lng + rnd.uniform(-0.008, 0.008), phone=owner.phone,
                           collection_instructions="Show your QR code at the counter. Bring a reusable bag 🌱")
        db.add(b)
        db.flush()
        for wd in range(7):
            db.add(MerchantOperatingHours(branch_id=b.id, weekday=wd, opens="07:00" if cat == "bakery" else "11:00",
                                          closes="23:30"))
        merchants.append((m, b))
        # 120 days of demo sales history (clearly flagged demo) for the AI forecaster
        base = rnd.randint(40, 120)
        for d in range(120, 0, -1):
            day = date.today() - timedelta(days=d)
            from foodsave_ai.calendar_kw import is_ramadan
            prepared = int(base * (1.15 if day.weekday() in (3, 4) else 1.0) * (1.3 if is_ramadan(day) else 1.0))
            waste = 0.08 + (0.07 if day.weekday() in (4, 5) else 0) + (0.06 if is_ramadan(day) else 0) + rnd.uniform(-0.03, 0.04)
            db.add(SalesHistory(merchant_id=m.id, day=day.isoformat(), units_prepared=prepared,
                                units_sold=int(prepared * (1 - max(0.0, waste))), is_demo=True))
    # pending (unverified) merchant to demo the admin approval workflow
    pend_owner = user("Owner of Mishref Cloud Kitchen (Demo)", "pending@demo.foodsave.kw", "+96560009999", "merchant")
    pm = Merchant(owner_id=pend_owner.id, name_en="Mishref Cloud Kitchen (Demo)", name_ar="مطبخ مشرف السحابي (تجريبي)",
                  category="cloud_kitchen", commercial_registration="DEMO-CR-9999", food_license_number="DEMO-FL-9999",
                  representative_name=pend_owner.name, email=pend_owner.email, phone=pend_owner.phone, status="pending",
                  agreement_accepted_at=now, safety_declared_at=now, is_demo=True)
    db.add(pm)
    db.flush()
    db.add(MerchantBranch(merchant_id=pm.id, name_en="Mishref Cloud Kitchen", name_ar="مطبخ مشرف السحابي",
                          governorate_id=govs["hawalli"].id, area_id=areas["Mishref"].id, lat=29.273, lng=48.059))

    create_demo_listings(db, merchants, cats)
    db.flush()
    _demo_orders(db, rnd, customer, customer2, merchants, cats)

    db.add(Favorite(user_id=customer.id, merchant_id=merchants[0][0].id))
    db.add(Favorite(user_id=customer.id, merchant_id=merchants[1][0].id))
    db.add_all([
        Coupon(code="RESCUE10", kind="percent", value=10, max_discount_fils=1000, per_user_limit=3),
        Coupon(code="WELCOME500", kind="fixed", value=500, min_order_fils=2000, per_user_limit=1),
        Promotion(title_en="Rescue tonight, save up to 70%", title_ar="أنقذ الليلة ووفر حتى ٧٠٪",
                  subtitle_en="Bakeries & restaurants near you", subtitle_ar="مخابز ومطاعم بالقرب منك",
                  image_url="/assets/food/bakery.jpg", link="#/explore?category=bakery", sort=1),
        Promotion(title_en="Family meals from KWD 2.500", title_ar="وجبات عائلية من ٢٫٥٠٠ د.ك",
                  subtitle_en="Machboos, grills & more", subtitle_ar="مجبوس ومشاوي والمزيد",
                  image_url="/assets/food/machboos.jpg", link="#/explore?type=family_meal", sort=2),
        Promotion(title_en="Use code RESCUE10", title_ar="استخدم الرمز RESCUE10",
                  subtitle_en="10% off your next rescue", subtitle_ar="خصم ١٠٪ على طلبك القادم",
                  image_url="/assets/food/produce.jpg", link="#/explore", sort=3),
        ApplicationSetting(key="donations_enabled", value={"enabled": True, "note": "demo only — confirm regulations before enabling in production"}),
        ApplicationSetting(key="cash_on_pickup_enabled", value={"enabled": True}),
        ApplicationSetting(key="commission", value={"default_bps": 1500, "note": "15% of completed order value (configurable)"}),
        ApplicationSetting(key="subscription_plans", value={"plans": [
            {"slug": "starter", "monthly_kwd": "0.000", "features": ["listings", "basic analytics"]},
            {"slug": "pro", "monthly_kwd": "15.000", "features": ["AI forecasts", "priority placement", "exports"]},
            {"slug": "enterprise", "monthly_kwd": "custom", "features": ["multi-branch", "ESG reporting", "API"]}],
            "note": "Placeholder prices — set real pricing before launch"}),
        ApplicationSetting(key="tax", value={"vat_enabled": False, "note": "Kuwait VAT status must be confirmed by a tax advisor"}),
    ])
    for name, cat, gov, area in [("Example Shawarma Stand", "restaurant", "Hawalli", "Hawalli"),
                                 ("Example Family Bakery", "bakery", "Farwaniya", "Khaitan")]:
        db.add(DirectoryRecord(name=name + " (Demo directory record)", category=cat, governorate=gov, area=area,
                               source="demo_seed"))
    db.commit()
    print("Seed complete. Demo password for all accounts:", DEMO_PASSWORD)


def create_demo_listings(db: Session, merchants, cats) -> None:
    now = utcnow()
    local_now = now.replace(tzinfo=timezone.utc).astimezone(KUWAIT_TZ)
    for (mi, cat, ten, tar, typ, orig, price, qty, w, start_h, dur_h, allergens, dietary, storage) in LISTINGS:
        m, b = merchants[mi]
        start = _round_hour(now) + timedelta(hours=start_h)
        end = now + timedelta(hours=dur_h, minutes=random.randint(0, 50))
        safe = end + timedelta(hours=1 if storage == "hot_held" else 6)
        l = SurplusListing(
            merchant_id=m.id, branch_id=b.id, category_id=cats[cat].id, title_en=ten, title_ar=tar,
            description_en=f"Safe, unsold {ten.lower()} from {m.name_en.replace(' (Demo)', '')}, prepared today and "
                           f"handled to food-safety standards. Rescue it before it goes to waste. (Demo listing)",
            description_ar=f"{tar} غير مباع وآمن من {m.name_ar.replace(' (تجريبي)', '')}، محضّر اليوم ومحفوظ وفق معايير "
                           f"سلامة الغذاء. أنقذه قبل أن يُهدر. (عرض تجريبي)",
            listing_type=typ, original_price_fils=int(orig * 1000), price_fils=int(price * 1000),
            min_price_fils=int(price * 1000 * 0.8), quantity_total=qty, quantity_available=qty, est_weight_kg=w,
            pickup_start=start, pickup_end=end, safe_until=safe, prepared_at=now - timedelta(hours=1),
            storage=storage, storage_instructions={"hot_held": "Eat within 1 hour or refrigerate immediately.",
                                                   "chilled": "Keep refrigerated at 0–5°C.",
                                                   "ambient": "Store in a cool, dry place."}[storage],
            ingredients="See merchant label. Demo data.", allergens_declared=True, dietary=dietary,
            donation_eligible=storage != "hot_held", safety_confirmed_at=now, safety_confirmed_by=m.owner_id,
            status="active", is_flash=price / orig <= 0.34, image_url=_img(cat, ten), published_at=now, is_demo=True,
        )
        db.add(l)
        db.flush()
        for a in allergens:
            db.add(ListingAllergen(listing_id=l.id, allergen=a))
    _ = local_now


def _demo_orders(db: Session, rnd, customer, customer2, merchants, cats) -> None:
    """Historical collected orders (demo) so dashboards and impact stats are not empty."""
    for k in range(48):
        m, b = merchants[k % len(merchants)]
        u = customer if k % 3 else customer2
        when = utcnow() - timedelta(days=rnd.randint(1, 29), hours=rnd.randint(0, 6))
        qty = rnd.randint(1, 3)
        orig, price = rnd.choice([(4500, 1500), (3200, 1200), (9000, 3500), (6000, 2000)])
        o = Order(code=f"FS-D{k:04d}", user_id=u.id, merchant_id=m.id, branch_id=b.id, status="collected",
                  subtotal_fils=price * qty, total_fils=price * qty, savings_fils=(orig - price) * qty,
                  commission_fils=price * qty * 1500 // 10000, payment_method="knet",
                  idempotency_key=f"demo-{k}", pickup_deadline=when + timedelta(hours=2), paid_at=when,
                  collected_at=when + timedelta(hours=1), created_at=when)
        db.add(o)
        db.flush()
        lid = db.scalar(select(SurplusListing.id).where(SurplusListing.merchant_id == m.id).limit(1))
        db.add(OrderItem(order_id=o.id, listing_id=lid, title_en="Rescue item (demo history)",
                         title_ar="عنصر إنقاذ (سجل تجريبي)", quantity=qty, unit_price_fils=price,
                         original_unit_fils=orig, est_weight_kg=0.6))
        db.add(PickupCode(order_id=o.id, pin="000000", qr_token=secrets.token_urlsafe(16), redeemed_at=o.collected_at))
        db.add(OrderStatusHistory(order_id=o.id, to_status="collected", created_at=o.collected_at))
        db.flush()
        db.refresh(o)
        record_order_impact(db, o)
        award_points(db, u.id, 10 * qty, "order_collected", o.id)


def refresh_demo_listings(db: Session) -> int:
    """Reset demo listing windows/quantities so the demo always has live offers."""
    now = utcnow()
    n = 0
    for l in db.scalars(select(SurplusListing).where(SurplusListing.is_demo.is_(True))):
        dur = random.randint(2, 8)
        l.pickup_start = _round_hour(now) - timedelta(hours=1)
        l.pickup_end = now + timedelta(hours=dur, minutes=random.randint(0, 50))
        l.safe_until = l.pickup_end + timedelta(hours=1 if l.storage == "hot_held" else 6)
        l.prepared_at = now - timedelta(hours=1)
        l.quantity_available = l.quantity_total
        l.status, l.status_reason = "active", None
        n += 1
    db.commit()
    return n


def main(argv: list[str]) -> None:
    if "--fresh" in argv:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if "--refresh-listings" in argv:
            print("Refreshed", refresh_demo_listings(db), "demo listings")
        else:
            seed(db)
    finally:
        db.close()


if __name__ == "__main__":
    main(sys.argv[1:])
