"""Notifications, sustainability impact and loyalty rewards."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import (
    DeviceToken, Favorite, LoyaltyPoint, MerchantBranch, Notification, NotificationPreference, Order, PushLog,
    SurplusListing, SustainabilityMetric, User, UserProfile,
)
from ..utils import KUWAIT_TZ, discount_pct, fils_to_kwd, haversine_km, utcnow


# ------------------------------------------------------------------ notifications
def prefs_for(db: Session, user_id: int) -> NotificationPreference:
    p = db.get(NotificationPreference, user_id)
    if not p:
        p = NotificationPreference(user_id=user_id, categories=[])
        db.add(p)
        db.flush()
    return p


def _in_quiet_hours(p: NotificationPreference, now_utc: datetime) -> bool:
    local = now_utc.replace(tzinfo=timezone.utc).astimezone(KUWAIT_TZ).strftime("%H:%M")
    s, e = p.quiet_start, p.quiet_end
    return (s <= local < e) if s < e else (local >= s or local < e)


def notify(db: Session, user_id: int, kind: str, title: tuple[str, str], body: tuple[str, str],
           data: dict | None = None, marketing: bool = False) -> Notification:
    """Store an in-app notification and dispatch (or simulate) a push.

    Marketing alerts respect quiet hours and the daily cap; transactional ones (order ready, refund) always send.
    """
    n = Notification(user_id=user_id, kind=kind, title_en=title[0], title_ar=title[1], body_en=body[0],
                     body_ar=body[1], data=data or {})
    db.add(n)
    p = prefs_for(db, user_id)
    status = "simulated" if not settings.fcm_server_key else "queued"
    now = utcnow()
    if not p.push_enabled:
        status = "suppressed_disabled"
    elif marketing:
        sent_today = db.scalar(select(func.count(PushLog.id)).where(
            PushLog.user_id == user_id, PushLog.created_at >= now - timedelta(hours=24),
            PushLog.status.in_(("simulated", "queued", "sent")), PushLog.marketing.is_(True)))
        if _in_quiet_hours(p, now):
            status = "suppressed_quiet"
        elif sent_today >= p.max_per_day:
            status = "suppressed_cap"
    tokens = [t.token for t in db.scalars(select(DeviceToken).where(DeviceToken.user_id == user_id))]
    db.add(PushLog(user_id=user_id, channel="push", status=status, marketing=marketing,
                   payload={"title": title[0], "body": body[0], "kind": kind, "tokens": len(tokens),
                            "marketing": marketing, "data": data or {}}))
    return n


def fan_out_new_listing(db: Session, listing: SurplusListing) -> int:
    """Alert favorite-merchant subscribers and nearby customers about a newly published listing."""
    branch: MerchantBranch = listing.branch
    pct = discount_pct(listing.original_price_fils, listing.price_fils)
    local_end = listing.pickup_end.replace(tzinfo=timezone.utc).astimezone(KUWAIT_TZ).strftime("%I:%M %p")
    recipients: set[int] = set()
    fav_users = db.scalars(select(Favorite.user_id).where(Favorite.merchant_id == listing.merchant_id)).all()
    for uid in fav_users:
        p = prefs_for(db, uid)
        if p.favorite_merchant_alerts:
            recipients.add(uid)
    # nearby customers with a saved location
    for prof in db.scalars(select(UserProfile).where(UserProfile.lat.is_not(None))):
        if prof.user_id in recipients:
            continue
        p = prefs_for(db, prof.user_id)
        if not p.nearby_alerts:
            continue
        if p.price_threshold_fils and listing.price_fils > p.price_threshold_fils:
            continue
        if p.categories and listing.category.slug not in p.categories:
            continue
        if haversine_km(prof.lat, prof.lng, branch.lat, branch.lng) <= p.nearby_radius_km:
            recipients.add(prof.user_id)
    owner = listing.merchant.owner_id
    recipients.discard(owner)
    for uid in recipients:
        notify(db, uid, "new_listing",
               ("Food Rescue Alert!", "تنبيه إنقاذ طعام!"),
               (f"{listing.title_en} at {listing.merchant.name_en}: {pct}% off. Reserve before {local_end}.",
                f"{listing.title_ar} من {listing.merchant.name_ar}: خصم {pct}٪. احجز قبل {local_end}."),
               {"listing_id": listing.id}, marketing=True)
    return len(recipients)


# ------------------------------------------------------------------ impact
def record_order_impact(db: Session, order: Order) -> SustainabilityMetric | None:
    """Called once when an order is collected. Unique(order_id) prevents double counting."""
    if db.scalar(select(SustainabilityMetric).where(SustainabilityMetric.order_id == order.id)):
        return None
    meals = sum(i.quantity for i in order.items)
    weight = round(sum(i.quantity * i.est_weight_kg for i in order.items), 3)
    m = SustainabilityMetric(
        order_id=order.id, user_id=order.user_id, merchant_id=order.merchant_id,
        governorate_id=order.branch.governorate_id, meals=meals, weight_kg=weight,
        co2e_kg=round(weight * settings.co2e_kg_per_kg_food, 3), money_saved_fils=order.savings_fils,
        revenue_recovered_fils=order.total_fils - order.commission_fils,
    )
    db.add(m)
    return m


def impact_summary(db: Session, *, user_id: int | None = None, merchant_id: int | None = None) -> dict:
    q = select(func.count(SustainabilityMetric.id), func.coalesce(func.sum(SustainabilityMetric.meals), 0),
               func.coalesce(func.sum(SustainabilityMetric.weight_kg), 0.0),
               func.coalesce(func.sum(SustainabilityMetric.co2e_kg), 0.0),
               func.coalesce(func.sum(SustainabilityMetric.money_saved_fils), 0),
               func.coalesce(func.sum(SustainabilityMetric.revenue_recovered_fils), 0))
    if user_id:
        q = q.where(SustainabilityMetric.user_id == user_id)
    if merchant_id:
        q = q.where(SustainabilityMetric.merchant_id == merchant_id)
    n, meals, kg, co2, saved, rev = db.execute(q).one()
    donations = db.scalar(select(func.count(SustainabilityMetric.id)).where(
        SustainabilityMetric.donation_id.is_not(None),
        *( [SustainabilityMetric.merchant_id == merchant_id] if merchant_id else [] )))
    return {
        "rescues": int(n), "meals_rescued": int(meals), "food_saved_kg": round(float(kg), 1),
        "co2e_avoided_kg": round(float(co2), 1), "money_saved": {"fils": int(saved), "kwd": fils_to_kwd(saved)},
        "revenue_recovered": {"fils": int(rev), "kwd": fils_to_kwd(rev)}, "donations_completed": int(donations or 0),
        "methodology": {"basis": "fulfilled orders and completed donations only",
                        "co2e_kg_per_kg_food": settings.co2e_kg_per_kg_food,
                        "note": "CO2e figures are estimates using a configurable factor, not audited measurements."},
    }


# ------------------------------------------------------------------ loyalty
LEVELS = [(0, "food_saver", "Food Saver", "موفّر الطعام"), (100, "green_hero", "Green Hero", "البطل الأخضر"),
          (400, "sustainability_champion", "Sustainability Champion", "بطل الاستدامة"),
          (1000, "ambassador", "Kuwait Food Rescue Ambassador", "سفير إنقاذ الطعام في الكويت")]


def award_points(db: Session, user_id: int, points: int, reason: str, order_id: int | None = None) -> None:
    exists = db.scalar(select(LoyaltyPoint).where(LoyaltyPoint.user_id == user_id, LoyaltyPoint.reason == reason,
                                                  LoyaltyPoint.order_id == order_id))
    if not exists:
        db.add(LoyaltyPoint(user_id=user_id, points=points, reason=reason, order_id=order_id))


def rewards_summary(db: Session, user: User) -> dict:
    pts = int(db.scalar(select(func.coalesce(func.sum(LoyaltyPoint.points), 0)).where(LoyaltyPoint.user_id == user.id)))
    current = LEVELS[0]
    nxt = None
    for i, lvl in enumerate(LEVELS):
        if pts >= lvl[0]:
            current = lvl
            nxt = LEVELS[i + 1] if i + 1 < len(LEVELS) else None
    rescues = db.scalar(select(func.count(SustainabilityMetric.id)).where(SustainabilityMetric.user_id == user.id))
    badges = []
    if rescues >= 1:
        badges.append({"slug": "first_rescue", "en": "First Rescue", "ar": "أول إنقاذ"})
    if rescues >= 5:
        badges.append({"slug": "five_rescues", "en": "5 Rescues", "ar": "٥ عمليات إنقاذ"})
    if rescues >= 20:
        badges.append({"slug": "twenty_rescues", "en": "20 Rescues", "ar": "٢٠ عملية إنقاذ"})
    return {
        "points": pts,
        "level": {"slug": current[1], "en": current[2], "ar": current[3], "min": current[0]},
        "next_level": ({"slug": nxt[1], "en": nxt[2], "ar": nxt[3], "min": nxt[0], "points_needed": nxt[0] - pts}
                       if nxt else None),
        "badges": badges,
        "monthly_goal": {"target_rescues": 4, "note": "Goals reward rescuing, not buying more than you need."},
    }
