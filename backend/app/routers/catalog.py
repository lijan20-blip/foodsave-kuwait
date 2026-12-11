"""Public discovery endpoints: metadata, home feed, search, map, listing & merchant detail."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import (
    ALLERGENS, DIETARY, LISTING_TYPES, Area, Category, Governorate, Merchant, MerchantBranch, Promotion, Review,
    SurplusListing, User,
)
from ..security import current_user_optional
from ..serializers import listing_out, merchant_out
from ..services.engagement import impact_summary
from ..utils import haversine_km, iso, utcnow

router = APIRouter(prefix="/api/v1", tags=["catalog"])

DEFAULT_LAT, DEFAULT_LNG = 29.3375, 48.0013  # Hawalli area — used when no location is shared


def _active_query():
    now = utcnow()
    return (select(SurplusListing).join(Merchant).join(MerchantBranch, SurplusListing.branch_id == MerchantBranch.id)
            .where(SurplusListing.status == "active", SurplusListing.quantity_available > 0,
                   SurplusListing.pickup_end > now, SurplusListing.safe_until > now, Merchant.status == "approved")
            .options(selectinload(SurplusListing.allergens), selectinload(SurplusListing.merchant),
                     selectinload(SurplusListing.branch).selectinload(MerchantBranch.governorate),
                     selectinload(SurplusListing.branch).selectinload(MerchantBranch.area),
                     selectinload(SurplusListing.category)))


@router.get("/meta")
def meta(db: Session = Depends(get_db)):
    govs = db.scalars(select(Governorate).order_by(Governorate.id)).all()
    areas = db.scalars(select(Area).order_by(Area.name_en)).all()
    cats = db.scalars(select(Category).order_by(Category.sort)).all()
    return {
        "currency": "KWD", "currency_decimals": 3, "timezone": "Asia/Kuwait",
        "governorates": [{"id": g.id, "slug": g.slug, "name_en": g.name_en, "name_ar": g.name_ar,
                          "lat": g.lat, "lng": g.lng} for g in govs],
        "areas": [{"id": a.id, "governorate_id": a.governorate_id, "name_en": a.name_en, "name_ar": a.name_ar,
                   "lat": a.lat, "lng": a.lng} for a in areas],
        "categories": [{"id": c.id, "slug": c.slug, "name_en": c.name_en, "name_ar": c.name_ar, "icon": c.icon}
                       for c in cats],
        "allergens": list(ALLERGENS), "dietary": list(DIETARY), "listing_types": list(LISTING_TYPES),
    }


@router.get("/listings")
def search_listings(
    db: Session = Depends(get_db),
    q: str | None = None,
    category: str | None = None,
    governorate: str | None = None,
    merchant_id: int | None = None,
    listing_type: str | None = Query(None, alias="type"),
    dietary: str | None = Query(None, description="comma separated, e.g. vegetarian,halal"),
    exclude_allergens: str | None = Query(None, description="comma separated"),
    max_price_fils: int | None = None,
    min_discount: int | None = None,
    lat: float | None = None,
    lng: float | None = None,
    radius_km: float | None = Query(None, gt=0, le=100),
    urgent: bool = False,
    donation: bool | None = None,
    sort: str = Query("recommended", pattern="^(recommended|distance|price|discount|ending)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    stmt = _active_query()
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(SurplusListing.title_en.ilike(like), SurplusListing.title_ar.ilike(like),
                              SurplusListing.description_en.ilike(like), Merchant.name_en.ilike(like),
                              Merchant.name_ar.ilike(like)))
    if category:
        stmt = stmt.join(Category, SurplusListing.category_id == Category.id).where(Category.slug == category)
    if governorate:
        stmt = stmt.join(Governorate, MerchantBranch.governorate_id == Governorate.id).where(Governorate.slug == governorate)
    if merchant_id:
        stmt = stmt.where(SurplusListing.merchant_id == merchant_id)
    if listing_type:
        stmt = stmt.where(SurplusListing.listing_type == listing_type)
    if max_price_fils is not None:
        stmt = stmt.where(SurplusListing.price_fils <= max_price_fils)
    if donation is not None:
        stmt = stmt.where(SurplusListing.donation_eligible.is_(donation))
    items = db.scalars(stmt).unique().all()

    want_diet = [d for d in (dietary or "").split(",") if d]
    no_allergens = {a for a in (exclude_allergens or "").split(",") if a}
    ref_lat, ref_lng = (lat, lng) if lat is not None and lng is not None else (DEFAULT_LAT, DEFAULT_LNG)
    out = []
    now = utcnow()
    for l in items:
        if want_diet and not all(d in (l.dietary or []) for d in want_diet):
            continue
        if no_allergens and ({a.allergen for a in l.allergens} & no_allergens):
            continue
        pct = round((l.original_price_fils - l.price_fils) * 100 / l.original_price_fils) if l.original_price_fils else 0
        if min_discount and pct < min_discount:
            continue
        dist = haversine_km(ref_lat, ref_lng, l.branch.lat, l.branch.lng)
        if radius_km and dist > radius_km:
            continue
        secs = (l.pickup_end - now).total_seconds()
        if urgent and secs > 2 * 3600:
            continue
        out.append((l, dist, pct, secs))

    keyf = {
        "distance": lambda t: t[1], "price": lambda t: t[0].price_fils, "discount": lambda t: -t[2],
        "ending": lambda t: t[3],
        # recommended: blend of discount, proximity, urgency and rating
        "recommended": lambda t: -(t[2] * 0.6 + max(0, 10 - t[1]) * 3 + (8 if t[3] < 7200 else 0)
                                   + t[0].merchant.rating_avg * 2),
    }[sort]
    out.sort(key=keyf)
    total = len(out)
    page_items = out[(page - 1) * per_page: page * per_page]
    return {"data": [listing_out(l, ref_lat, ref_lng) for l, *_ in page_items],
            "meta": {"total": total, "page": page, "per_page": per_page,
                     "last_page": max(1, (total + per_page - 1) // per_page)}}


@router.get("/home")
def home(db: Session = Depends(get_db), lat: float | None = None, lng: float | None = None,
         user: User | None = Depends(current_user_optional)):
    ref_lat, ref_lng = (lat, lng) if lat is not None and lng is not None else (
        (user.profile.lat, user.profile.lng) if user and user.profile and user.profile.lat else (DEFAULT_LAT, DEFAULT_LNG))
    listings = db.scalars(_active_query()).unique().all()
    now = utcnow()

    def ser(ls):
        return [listing_out(l, ref_lat, ref_lng) for l in ls]

    def pct(l):
        return (l.original_price_fils - l.price_fils) / l.original_price_fils if l.original_price_fils else 0

    by_dist = sorted(listings, key=lambda l: haversine_km(ref_lat, ref_lng, l.branch.lat, l.branch.lng))
    sections = [
        {"key": "best_deals", "title_en": "Today's best rescue deals", "title_ar": "أفضل عروض الإنقاذ اليوم",
         "items": ser(sorted(listings, key=pct, reverse=True)[:10])},
        {"key": "urgent", "title_en": "Urgent rescues — ending soon", "title_ar": "إنقاذ عاجل — ينتهي قريباً",
         "items": ser(sorted([l for l in listings if (l.pickup_end - now).total_seconds() < 3 * 3600],
                             key=lambda l: l.pickup_end)[:10])},
        {"key": "nearby", "title_en": "Near you", "title_ar": "بالقرب منك", "items": ser(by_dist[:10])},
        {"key": "surprise_bags", "title_en": "Surprise bags", "title_ar": "أكياس المفاجآت",
         "items": ser([l for l in listings if l.listing_type in ("surprise_bag", "rescue_bag")][:10])},
        {"key": "bakery", "title_en": "Bakery & desserts", "title_ar": "المخبوزات والحلويات",
         "items": ser([l for l in listings if l.category.slug in ("bakery", "desserts")][:10])},
        {"key": "grocery", "title_en": "Supermarket & grocery offers", "title_ar": "عروض السوبرماركت والبقالة",
         "items": ser([l for l in listings if l.merchant.category in ("supermarket", "grocery")][:10])},
        {"key": "family", "title_en": "Family meals tonight", "title_ar": "وجبات عائلية الليلة",
         "items": ser([l for l in listings if l.listing_type == "family_meal"][:10])},
        {"key": "vegetarian", "title_en": "Vegetarian picks", "title_ar": "خيارات نباتية",
         "items": ser([l for l in listings if "vegetarian" in (l.dietary or [])][:10])},
    ]
    if user and user.profile and user.profile.personalization_consent:
        from ..ai_bridge import recommend_for_user
        rec = recommend_for_user(db, user, listings, ref_lat, ref_lng, limit=10)
        sections.insert(1, {"key": "for_you", "title_en": "Recommended for you", "title_ar": "مقترحة لك",
                            "items": [dict(listing_out(l, ref_lat, ref_lng), why=why) for l, why in rec]})
    new_merchants = db.scalars(select(Merchant).where(Merchant.status == "approved")
                               .order_by(Merchant.verified_at.desc()).limit(8)).all()
    promos = db.scalars(select(Promotion).where(Promotion.is_active.is_(True)).order_by(Promotion.sort)).all()
    cats = db.scalars(select(Category).order_by(Category.sort)).all()
    return {
        "location": {"lat": ref_lat, "lng": ref_lng},
        "promotions": [{"id": p.id, "title_en": p.title_en, "title_ar": p.title_ar, "subtitle_en": p.subtitle_en,
                        "subtitle_ar": p.subtitle_ar, "image_url": p.image_url, "link": p.link,
                        "sponsored": p.is_sponsored} for p in promos],
        "categories": [{"slug": c.slug, "name_en": c.name_en, "name_ar": c.name_ar, "icon": c.icon} for c in cats],
        "sections": [s for s in sections if s["items"]],
        "new_merchants": [merchant_out(m) for m in new_merchants],
        "impact": impact_summary(db),
        "active_offers": len(listings),
    }


@router.get("/listings/{listing_id}")
def listing_detail(listing_id: int, lat: float | None = None, lng: float | None = None, db: Session = Depends(get_db)):
    l = db.get(SurplusListing, listing_id)
    if not l or l.status in ("draft",) or l.merchant.status != "approved":
        raise HTTPException(404, detail={"code": "not_found", "message": "Listing not found"})
    return listing_out(l, lat if lat is not None else DEFAULT_LAT, lng if lng is not None else DEFAULT_LNG)


@router.get("/merchants/{merchant_id}")
def merchant_detail(merchant_id: int, db: Session = Depends(get_db)):
    m = db.get(Merchant, merchant_id)
    if not m or m.status != "approved":
        raise HTTPException(404, detail={"code": "not_found", "message": "Merchant not found"})
    reviews = db.scalars(select(Review).where(Review.merchant_id == m.id, Review.is_hidden.is_(False))
                         .order_by(Review.id.desc()).limit(10)).all()
    listings = db.scalars(_active_query().where(SurplusListing.merchant_id == m.id)).unique().all()
    d = merchant_out(m)
    d["branches"] = [{"id": b.id, "name_en": b.name_en, "name_ar": b.name_ar, "lat": b.lat, "lng": b.lng,
                      "governorate": b.governorate.name_en} for b in m.branches if b.is_active]
    d["listings"] = [listing_out(l) for l in listings]
    d["reviews"] = [{"rating": r.rating, "comment": r.comment, "created_at": iso(r.created_at)} for r in reviews]
    return d


@router.get("/map")
def map_markers(db: Session = Depends(get_db), lat: float | None = None, lng: float | None = None,
                radius_km: float = Query(30, gt=0, le=200), category: str | None = None):
    """One marker per branch with live offer count and lowest price (client clusters further)."""
    ref_lat, ref_lng = (lat, lng) if lat is not None else (DEFAULT_LAT, DEFAULT_LNG)
    stmt = _active_query()
    if category:
        stmt = stmt.join(Category, SurplusListing.category_id == Category.id).where(Category.slug == category)
    markers: dict[int, dict] = {}
    for l in db.scalars(stmt).unique():
        b = l.branch
        dist = haversine_km(ref_lat, ref_lng, b.lat, b.lng)
        if dist > radius_km:
            continue
        mk = markers.setdefault(b.id, {
            "branch_id": b.id, "merchant_id": l.merchant_id, "name_en": l.merchant.name_en,
            "name_ar": l.merchant.name_ar, "category": l.merchant.category, "lat": b.lat, "lng": b.lng,
            "governorate": b.governorate.slug, "distance_km": round(dist, 2), "offers": 0,
            "min_price_fils": None, "max_discount": 0, "logo_url": l.merchant.logo_url})
        mk["offers"] += l.quantity_available
        mk["min_price_fils"] = l.price_fils if mk["min_price_fils"] is None else min(mk["min_price_fils"], l.price_fils)
        mk["max_discount"] = max(mk["max_discount"], round((l.original_price_fils - l.price_fils) * 100 / l.original_price_fils))
    return {"center": {"lat": ref_lat, "lng": ref_lng}, "markers": sorted(markers.values(), key=lambda m: m["distance_km"])}


@router.get("/impact")
def public_impact(db: Session = Depends(get_db)):
    from ..models import SustainabilityMetric
    rows = db.execute(select(Governorate.slug, Governorate.name_en, Governorate.name_ar,
                             func.coalesce(func.sum(SustainabilityMetric.meals), 0),
                             func.coalesce(func.sum(SustainabilityMetric.weight_kg), 0.0))
                      .join(SustainabilityMetric, SustainabilityMetric.governorate_id == Governorate.id, isouter=True)
                      .group_by(Governorate.id).order_by(Governorate.id)).all()
    merchants = db.scalar(select(func.count(Merchant.id)).where(Merchant.status == "approved"))
    out = impact_summary(db)
    out["participating_merchants"] = merchants
    out["by_governorate"] = [{"slug": r[0], "name_en": r[1], "name_ar": r[2], "meals": int(r[3]),
                              "food_saved_kg": round(float(r[4]), 1)} for r in rows]
    out["sdgs"] = [{"goal": 2, "en": "Zero Hunger"}, {"goal": 12, "en": "Responsible Consumption and Production"},
                   {"goal": 13, "en": "Climate Action"}]
    return out
