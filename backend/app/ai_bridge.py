"""Bridge between the API and the AI engine.

If AI_SERVICE_URL is set, calls the separate FastAPI AI service over authenticated internal HTTP.
Otherwise (local demo) imports the same engine in-process. Either way, failures fall back to rules.
"""
from __future__ import annotations

import logging
import sys
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import PROJECT_DIR, settings
from .models import (
    AiPrediction, AiUsage, Area, Favorite, Merchant, Order, OrderItem, SalesHistory, SurplusListing, User,
)
from .utils import haversine_km, utcnow

log = logging.getLogger("foodsave.ai")
_ai_path = str(PROJECT_DIR / "ai-service")
if _ai_path not in sys.path:
    sys.path.insert(0, _ai_path)

from foodsave_ai import assistant as ai_assistant  # noqa: E402
from foodsave_ai import forecasting, listing_writer, pricing, recommend  # noqa: E402


def _remote(path: str, payload: dict) -> dict | None:
    if not settings.ai_service_url:
        return None
    try:
        import httpx
        r = httpx.post(settings.ai_service_url.rstrip("/") + path, json=payload, timeout=10,
                       headers={"Authorization": f"Bearer {settings.ai_internal_token}"})
        r.raise_for_status()
        return r.json()
    except Exception as e:  # noqa: BLE001
        log.warning("AI service call %s failed, using in-process fallback: %s", path, e)
        return None


def _usage(db: Session, user: User | None, feature: str, engine: str):
    db.add(AiUsage(user_id=user.id if user else None, feature=feature, engine=engine))


# ------------------------------------------------------------------ recommendations
def recommend_for_user(db: Session, user: User, listings: list[SurplusListing], lat: float, lng: float,
                       limit: int = 10) -> list[tuple[SurplusListing, list[str]]]:
    prof = user.profile
    fav_m = db.scalars(select(Favorite.merchant_id).where(Favorite.user_id == user.id,
                                                          Favorite.merchant_id.is_not(None))).all()
    bought = dict(db.execute(select(SurplusListing.category_id, func.count(OrderItem.id))
                             .join(OrderItem, OrderItem.listing_id == SurplusListing.id)
                             .join(Order, Order.id == OrderItem.order_id)
                             .where(Order.user_id == user.id).group_by(SurplusListing.category_id)).all())
    by_id = {l.id: l for l in listings}
    now = utcnow()
    u = {"dietary": prof.dietary if prof else [], "favorite_categories": prof.favorite_categories if prof else [],
         "favorite_merchants": list(fav_m), "budget_fils": prof.budget_fils if prof else None,
         "purchased_categories": {l.category.slug: bought.get(l.category_id, 0) for l in listings}}
    items = [{"id": l.id, "category": l.category.slug, "merchant_id": l.merchant_id, "price_fils": l.price_fils,
              "discount_pct": round((l.original_price_fils - l.price_fils) * 100 / l.original_price_fils),
              "distance_km": haversine_km(lat, lng, l.branch.lat, l.branch.lng), "dietary": l.dietary or [],
              "rating": l.merchant.rating_avg, "minutes_left": (l.pickup_end - now).total_seconds() / 60}
             for l in listings]
    res = _remote("/v1/recommend", {"user": u, "items": items, "limit": limit})
    ranked = res["results"] if res else recommend.rank(u, items, limit)
    return [(by_id[r["id"]], r["why"]) for r in ranked if r["id"] in by_id]


# ------------------------------------------------------------------ forecasting
def merchant_history(db: Session, m: Merchant, days: int = 120) -> list[dict]:
    since = (date.today() - timedelta(days=days)).isoformat()
    rows = db.scalars(select(SalesHistory).where(SalesHistory.merchant_id == m.id, SalesHistory.day >= since,
                                                 SalesHistory.category_slug == "all").order_by(SalesHistory.day)).all()
    return [{"day": r.day, "units_prepared": r.units_prepared, "units_sold": r.units_sold} for r in rows]


def forecast_for_merchant(db: Session, m: Merchant, days: int = 7) -> dict:
    hist = merchant_history(db, m)
    out = _remote("/v1/forecast", {"history": hist, "horizon_days": days})
    if not out:
        out = forecasting.forecast_surplus(hist, days, start=date.today())
        out["insights"] = forecasting.unsold_insights(hist)
    for d in out["days"]:
        db.add(AiPrediction(merchant_id=m.id, target_date=d["day"], predicted_units=d["predicted_surplus_units"],
                            lower=d["lower"], upper=d["upper"], method=out["method"]))
    out["history_is_demo"] = bool(db.scalar(select(SalesHistory.is_demo).where(SalesHistory.merchant_id == m.id).limit(1)))
    db.commit()
    return out


def pricing_for_listing(l: SurplusListing) -> dict:
    now = utcnow()
    payload = {"original_fils": l.original_price_fils, "current_fils": l.price_fils, "min_fils": l.min_price_fils,
               "hours_left": max(0.0, (l.pickup_end - now).total_seconds() / 3600),
               "quantity_total": l.quantity_total, "quantity_available": l.quantity_available,
               "category": l.category.slug,
               "hours_listed": max(0.1, (now - (l.published_at or l.created_at)).total_seconds() / 3600)}
    return _remote("/v1/pricing", payload) or pricing.recommend_price(**payload)


def write_listing(db: Session, user: User, name: str, category: str | None, notes: str, merchant: str) -> dict:
    out = _remote("/v1/listing-writer", {"product_name": name, "category": category, "notes": notes,
                                         "merchant": merchant})
    if not out:
        out = None
        if settings.gemini_api_key:
            try:
                out = listing_writer.write_gemini(name, category, notes, merchant, api_key=settings.gemini_api_key,
                                                  model=settings.gemini_model)
            except Exception as e:  # noqa: BLE001
                log.warning("Gemini listing writer failed: %s", e)
        if not out and settings.openai_api_key:
            try:
                out = listing_writer.write_openai(name, category, notes, merchant, api_key=settings.openai_api_key,
                                                  model=settings.openai_model)
            except Exception as e:  # noqa: BLE001
                log.warning("OpenAI listing writer failed: %s", e)
        out = out or listing_writer.write_rules(name, category, notes, merchant)
    _usage(db, user, "listing_writer", out.get("engine", "rules"))
    db.commit()
    return out


# ------------------------------------------------------------------ assistant
def _search_fn(db: Session):
    from .routers.catalog import search_listings

    defaults = dict(q=None, category=None, governorate=None, merchant_id=None, listing_type=None, dietary=None,
                    exclude_allergens=None, max_price_fils=None, min_discount=None, lat=None, lng=None,
                    radius_km=None, urgent=False, donation=None, sort="recommended", page=1, per_page=20)

    def run(params: dict) -> dict:
        p = dict(defaults)
        for k, v in params.items():
            k = "listing_type" if k == "type" else k
            if k in p and v not in (None, ""):
                p[k] = v
        if p["sort"] not in ("recommended", "distance", "price", "discount", "ending"):
            p["sort"] = "recommended"
        return search_listings(db=db, **p)
    return run


def assistant_chat(db: Session, user: User | None, message: str, lat: float | None, lng: float | None) -> dict:
    areas = [{"name_en": a.name_en, "name_ar": a.name_ar, "lat": a.lat, "lng": a.lng}
             for a in db.scalars(select(Area))]
    base = _search_fn(db)

    def search(params: dict) -> dict:
        if lat is not None and "lat" not in params:
            params = {**params, "lat": lat, "lng": lng}
        return base(params)

    out = None
    if settings.gemini_api_key:
        try:
            out = ai_assistant.gemini_chat(message, api_key=settings.gemini_api_key, model=settings.gemini_model,
                                           search_fn=search, areas=areas)
        except Exception as e:  # noqa: BLE001
            log.warning("Gemini assistant failed, trying next engine: %s", e)
    if not out and settings.openai_api_key:
        try:
            out = ai_assistant.openai_chat(message, api_key=settings.openai_api_key, model=settings.openai_model,
                                           search_fn=search, areas=areas)
        except Exception as e:  # noqa: BLE001
            log.warning("OpenAI assistant failed, using rules: %s", e)
    if not out:
        out = ai_assistant.rule_chat(message, search_fn=search, areas=areas)
    _usage(db, user, "assistant", out["engine"])
    db.commit()
    return out
