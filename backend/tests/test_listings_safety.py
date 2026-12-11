from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import Notification, SurplusListing
from app.services.safety import auto_disable_listings
from app.utils import utcnow
from conftest import login


def iso(dt):
    return dt.replace(tzinfo=timezone.utc).isoformat()


def payload(**over):
    now = datetime.now(timezone.utc)
    p = {"branch_id": 1, "category": "bakery", "title_en": "Cinnamon Rolls", "title_ar": "لفائف القرفة",
         "original_price_kwd": 3.0, "price_kwd": 1.0, "min_price_kwd": 0.8, "quantity": 5, "storage": "ambient",
         "pickup_start": now.isoformat(), "pickup_end": (now + timedelta(hours=2)).isoformat(),
         "safe_until": (now + timedelta(hours=4)).isoformat(), "prepared_at": (now - timedelta(hours=1)).isoformat(),
         "allergens": ["gluten", "milk"], "allergens_declared": True, "dietary": ["vegetarian"],
         "safety_confirmed": True}
    p.update(over)
    return p


def test_merchant_publishes_listing_and_followers_are_alerted(client, merchant, db):
    r = client.post("/api/v1/merchant/listings", json=payload(), headers=merchant)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "active" and d["discount_percent"] == 67 and d["price"]["kwd"] == "1.000"
    assert d["customers_alerted"] >= 1  # demo customer follows Al Bahar Bakery
    n = db.scalar(select(Notification).where(Notification.kind == "new_listing"))
    assert "67% off" in n.body_en and "خصم" in n.body_ar


def test_safety_rules_block_unsafe_listings(client, merchant):
    now = datetime.now(timezone.utc)
    cases = {
        "safety_not_confirmed": payload(safety_confirmed=False),
        "allergens_required": payload(allergens_declared=False),
        "price_above_original": payload(price_kwd=4.0),
        "below_min_price": payload(price_kwd=0.5),
        "window_after_safe": payload(safe_until=(now + timedelta(hours=1)).isoformat()),
        "window_passed": payload(pickup_end=(now - timedelta(minutes=30)).isoformat(),
                                 pickup_start=(now - timedelta(hours=1)).isoformat()),
        "expired": payload(safe_until=(now - timedelta(minutes=1)).isoformat()),
        "ineligible_food": payload(description_en="plate leftovers from buffet"),
        "too_long_since_prep": payload(storage="hot_held", prepared_at=(now - timedelta(hours=6)).isoformat()),
        "use_by_passed": payload(date_label_type="use_by", date_label_value=(now + timedelta(hours=1)).isoformat()),
        "invalid_allergen": payload(allergens=["unicorn"]),
    }
    for code, body in cases.items():
        r = client.post("/api/v1/merchant/listings", json=body, headers=merchant)
        assert r.status_code == 422, (code, r.text)
        assert r.json()["error"]["code"] == code, (code, r.json())


def test_unverified_merchant_cannot_publish_until_admin_approves(client, admin):
    pending = login(client, "pending@demo.foodsave.kw")
    me = client.get("/api/v1/merchant/me", headers=pending).json()
    body = payload(branch_id=me["branches"][0]["id"])
    r = client.post("/api/v1/merchant/listings", json=body, headers=pending)
    assert r.status_code == 422 and r.json()["error"]["code"] == "merchant_not_verified"
    rej = client.post(f"/api/v1/admin/merchants/{me['id']}/decision", json={"decision": "reject"}, headers=admin)
    assert rej.status_code == 422  # reason required
    ok = client.post(f"/api/v1/admin/merchants/{me['id']}/decision", json={"decision": "approve"}, headers=admin)
    assert ok.json()["status"] == "approved"
    assert client.post("/api/v1/merchant/listings", json=body, headers=pending).status_code == 200


def test_merchant_registration_and_document_upload(client):
    r = client.post("/api/v1/auth/register", json={"name": "Owner", "email": "o@biz.kw", "password": "Passw0rd!!",
                                                   "privacy_consent": True})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    body = {"name_en": "New Bakery", "name_ar": "مخبز جديد", "category": "bakery", "commercial_registration": "CR-555",
            "food_license_number": "FL-555", "representative_name": "Owner", "email": "o@biz.kw", "phone": "55667788",
            "accept_agreement": True, "food_safety_declaration": True,
            "branch": {"governorate_id": 2, "lat": 29.33, "lng": 48.07}}
    m = client.post("/api/v1/merchant/register", json=body, headers=h)
    assert m.status_code == 200 and m.json()["status"] == "pending"
    bad = client.post("/api/v1/merchant/documents", headers=h, data={"doc_type": "food_license"},
                      files={"file": ("x.pdf", b"not a pdf", "application/pdf")})
    assert bad.status_code == 415
    ok = client.post("/api/v1/merchant/documents", headers=h, data={"doc_type": "food_license"},
                     files={"file": ("license.pdf", b"%PDF-1.4 demo", "application/pdf")})
    assert ok.status_code == 200
    outside = dict(body, commercial_registration="CR-556", branch={"governorate_id": 2, "lat": 25.0, "lng": 55.0})
    r2 = client.post("/api/v1/auth/register", json={"name": "O2", "email": "o2@biz.kw", "password": "Passw0rd!!",
                                                    "privacy_consent": True})
    h2 = {"Authorization": f"Bearer {r2.json()['token']}"}
    assert client.post("/api/v1/merchant/register", json=outside, headers=h2).json()["error"]["code"] == "invalid_location"


def test_auto_disable_expired_and_sold_out(db, client):
    l1, l2 = db.scalars(select(SurplusListing).limit(2)).all()
    l1.pickup_end = utcnow() - timedelta(minutes=1)
    l2.quantity_available = 0
    db.commit()
    res = auto_disable_listings(db)
    assert res["expired"] >= 1 and res["sold_out"] >= 1
    db.refresh(l1), db.refresh(l2)
    assert l1.status == "expired" and l2.status == "sold_out"
    ids = [x["id"] for x in client.get("/api/v1/listings?per_page=100").json()["data"]]
    assert l1.id not in ids and l2.id not in ids


def test_search_filters(client):
    veg = client.get("/api/v1/listings?dietary=vegan&per_page=100").json()["data"]
    assert veg and all("vegan" in x["dietary"] for x in veg)
    no_gluten = client.get("/api/v1/listings?exclude_allergens=gluten&per_page=100").json()["data"]
    assert all("gluten" not in x["allergens"] for x in no_gluten)
    near = client.get("/api/v1/listings?lat=29.3339&lng=48.0761&radius_km=2&per_page=100").json()["data"]
    assert near and all(x["distance_km"] <= 2 for x in near)
    cheap = client.get("/api/v1/listings?max_price_fils=1000&sort=price").json()["data"]
    assert all(x["price"]["fils"] <= 1000 for x in cheap)
    assert [x["price"]["fils"] for x in cheap] == sorted(x["price"]["fils"] for x in cheap)
    gov = client.get("/api/v1/listings?governorate=jahra").json()["data"]
    assert gov and all(x["branch"]["governorate"]["slug"] == "jahra" for x in gov)
    m = client.get("/api/v1/map").json()["markers"]
    assert m and {"lat", "lng", "offers", "min_price_fils"} <= set(m[0])


def test_home_is_bilingual(client):
    h = client.get("/api/v1/home").json()
    assert h["sections"] and all(s["title_ar"] for s in h["sections"])
    item = h["sections"][0]["items"][0]
    assert item["title_ar"] and item["merchant"]["name_ar"] and item["price"]["kwd"].count(".") == 1
    assert len(item["price"]["kwd"].split(".")[1]) == 3  # KWD three decimals
