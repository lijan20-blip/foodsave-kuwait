"""Consistent JSON shapes for API responses."""
from __future__ import annotations

from .models import Merchant, MerchantBranch, Order, SurplusListing
from .services.safety import listing_is_purchasable
from .utils import discount_pct, haversine_km, iso, money, utcnow


def branch_out(b: MerchantBranch) -> dict:
    return {
        "id": b.id, "name_en": b.name_en, "name_ar": b.name_ar, "lat": b.lat, "lng": b.lng,
        "governorate": {"id": b.governorate.id, "slug": b.governorate.slug, "name_en": b.governorate.name_en,
                        "name_ar": b.governorate.name_ar},
        "area": ({"id": b.area.id, "name_en": b.area.name_en, "name_ar": b.area.name_ar} if b.area else None),
        "block": b.block, "street": b.street, "building": b.building,
        "collection_instructions": b.collection_instructions, "phone": b.phone,
    }


def merchant_out(m: Merchant, full: bool = False) -> dict:
    d = {
        "id": m.id, "name_en": m.name_en, "name_ar": m.name_ar, "category": m.category, "logo_url": m.logo_url,
        "cover_url": m.cover_url, "rating": round(m.rating_avg, 1), "rating_count": m.rating_count,
        "status": m.status, "is_demo": m.is_demo, "is_featured": m.is_featured,
    }
    if full:
        d.update({"email": m.email, "phone": m.phone, "commercial_registration": m.commercial_registration,
                  "food_license_number": m.food_license_number, "representative_name": m.representative_name,
                  "rejection_reason": m.rejection_reason, "verified_at": iso(m.verified_at),
                  "created_at": iso(m.created_at), "branches": [branch_out(b) for b in m.branches]})
    return d


def listing_out(l: SurplusListing, lat: float | None = None, lng: float | None = None) -> dict:
    ok, reason = listing_is_purchasable(l)
    now = utcnow()
    d = {
        "id": l.id, "title_en": l.title_en, "title_ar": l.title_ar, "description_en": l.description_en,
        "description_ar": l.description_ar, "type": l.listing_type, "image_url": l.image_url,
        "category": {"slug": l.category.slug, "name_en": l.category.name_en, "name_ar": l.category.name_ar,
                     "icon": l.category.icon},
        "merchant": merchant_out(l.merchant), "branch": branch_out(l.branch),
        "original_price": money(l.original_price_fils), "price": money(l.price_fils),
        "savings": money(l.original_price_fils - l.price_fils),
        "discount_percent": discount_pct(l.original_price_fils, l.price_fils),
        "quantity_available": l.quantity_available, "quantity_total": l.quantity_total,
        "pickup_start": iso(l.pickup_start), "pickup_end": iso(l.pickup_end), "safe_until": iso(l.safe_until),
        "seconds_left": max(0, int((l.pickup_end - now).total_seconds())),
        "is_urgent": ok and (l.pickup_end - now).total_seconds() < 2 * 3600,
        "storage": l.storage, "storage_instructions": l.storage_instructions, "ingredients": l.ingredients,
        "allergens": sorted(a.allergen for a in l.allergens), "allergens_declared": l.allergens_declared,
        "dietary": l.dietary or [], "donation_eligible": l.donation_eligible, "is_flash": l.is_flash,
        "status": l.status, "purchasable": ok, "unavailable_reason": reason, "is_demo": l.is_demo,
        "date_label": {"type": l.date_label_type, "value": iso(l.date_label_value)},
    }
    if lat is not None and lng is not None:
        d["distance_km"] = round(haversine_km(lat, lng, l.branch.lat, l.branch.lng), 2)
    return d


def order_out(o: Order, include_pickup: bool = True) -> dict:
    d = {
        "id": o.id, "code": o.code, "status": o.status, "payment_method": o.payment_method,
        "merchant": merchant_out(o.merchant), "branch": branch_out(o.branch),
        "items": [{"listing_id": i.listing_id, "title_en": i.title_en, "title_ar": i.title_ar,
                   "quantity": i.quantity, "unit_price": money(i.unit_price_fils),
                   "original_unit_price": money(i.original_unit_fils)} for i in o.items],
        "subtotal": money(o.subtotal_fils), "discount": money(o.discount_fils), "total": money(o.total_fils),
        "savings": money(o.savings_fils), "pickup_deadline": iso(o.pickup_deadline),
        "created_at": iso(o.created_at), "paid_at": iso(o.paid_at), "collected_at": iso(o.collected_at),
    }
    if include_pickup and o.pickup and o.status in ("paid", "confirmed", "ready"):
        d["pickup"] = {"pin": o.pickup.pin, "qr_payload": f"FOODSAVE:{o.code}:{o.pickup.qr_token}"}
    return d
