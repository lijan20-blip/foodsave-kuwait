"""Customer endpoints: favorites, cart, checkout, orders, reviews, notifications, rewards, reports."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (
    Address, Cart, CartItem, DeviceToken, Favorite, FoodSafetyReport, Merchant, Notification, Order, Review,
    SupportTicket, SurplusListing, User,
)
from ..security import current_user
from ..serializers import listing_out, merchant_out, order_out
from ..services import orders as order_svc
from ..services.engagement import impact_summary, prefs_for, rewards_summary
from ..services.safety import listing_is_purchasable
from ..utils import iso, money, utcnow

router = APIRouter(prefix="/api/v1", tags=["customer"])


# ------------------------------------------------------------------ favorites
class FavoriteIn(BaseModel):
    merchant_id: int | None = None
    listing_id: int | None = None


@router.get("/favorites")
def list_favorites(user: User = Depends(current_user), db: Session = Depends(get_db)):
    favs = db.scalars(select(Favorite).where(Favorite.user_id == user.id).order_by(Favorite.id.desc())).all()
    merchants, listings = [], []
    for f in favs:
        if f.merchant_id:
            m = db.get(Merchant, f.merchant_id)
            if m and m.status == "approved":
                merchants.append(merchant_out(m))
        if f.listing_id:
            l = db.get(SurplusListing, f.listing_id)
            if l:
                listings.append(listing_out(l))
    return {"merchants": merchants, "listings": listings}


@router.post("/favorites")
def add_favorite(body: FavoriteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if bool(body.merchant_id) == bool(body.listing_id):
        raise HTTPException(422, detail={"code": "invalid", "message": "Provide merchant_id or listing_id"})
    exists = db.scalar(select(Favorite).where(Favorite.user_id == user.id, Favorite.merchant_id == body.merchant_id,
                                              Favorite.listing_id == body.listing_id))
    if not exists:
        db.add(Favorite(user_id=user.id, merchant_id=body.merchant_id, listing_id=body.listing_id))
        db.commit()
    return {"favorited": True}


@router.delete("/favorites")
def remove_favorite(merchant_id: int | None = None, listing_id: int | None = None,
                    user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.merchant_id == merchant_id,
                                      Favorite.listing_id == listing_id))
    db.commit()
    return {"favorited": False}


# ------------------------------------------------------------------ cart
class CartAdd(BaseModel):
    listing_id: int
    quantity: int = Field(1, ge=1, le=20)
    replace_cart: bool = False


def _cart(db: Session, user: User) -> Cart:
    c = db.scalar(select(Cart).where(Cart.user_id == user.id))
    if not c:
        c = Cart(user_id=user.id)
        db.add(c)
        db.flush()
    return c


def cart_out(c: Cart) -> dict:
    items, subtotal, original = [], 0, 0
    for i in c.items:
        l = i.listing
        ok, reason = listing_is_purchasable(l)
        items.append({"id": i.id, "quantity": i.quantity, "listing": listing_out(l), "available": ok,
                      "unavailable_reason": reason, "line_total": money(l.price_fils * i.quantity)})
        subtotal += l.price_fils * i.quantity
        original += l.original_price_fils * i.quantity
    return {"items": items, "subtotal": money(subtotal), "savings": money(original - subtotal),
            "merchant": merchant_out(c.items[0].listing.merchant) if c.items else None,
            "count": sum(i.quantity for i in c.items)}


@router.get("/cart")
def get_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _cart(db, user)
    db.commit()
    return cart_out(c)


@router.post("/cart/items")
def add_to_cart(body: CartAdd, user: User = Depends(current_user), db: Session = Depends(get_db)):
    l = db.get(SurplusListing, body.listing_id)
    if not l:
        raise HTTPException(404, detail={"code": "not_found", "message": "Listing not found"})
    ok, reason = listing_is_purchasable(l)
    if not ok:
        raise HTTPException(409, detail={"code": "unavailable", "message": f"This offer is {reason}.", "reason": reason})
    c = _cart(db, user)
    if c.items and c.items[0].listing.merchant_id != l.merchant_id:
        if not body.replace_cart:
            raise HTTPException(409, detail={"code": "cart_merchant_conflict",
                                             "message": "Your cart has items from another merchant. Replace them?"})
        c.items.clear()
        db.flush()
    item = next((i for i in c.items if i.listing_id == l.id), None)
    qty = (item.quantity if item else 0) + body.quantity
    if qty > l.quantity_available:
        raise HTTPException(409, detail={"code": "insufficient_quantity",
                                         "message": f"Only {l.quantity_available} left.", "available": l.quantity_available})
    if item:
        item.quantity = qty
    else:
        c.items.append(CartItem(listing_id=l.id, quantity=body.quantity))
    db.commit()
    db.refresh(c)
    return cart_out(c)


@router.patch("/cart/items/{item_id}")
def update_cart_item(item_id: int, quantity: int = Query(ge=0, le=20), user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    c = _cart(db, user)
    item = next((i for i in c.items if i.id == item_id), None)
    if not item:
        raise HTTPException(404, detail={"code": "not_found", "message": "Cart item not found"})
    if quantity == 0:
        c.items.remove(item)
    else:
        if quantity > item.listing.quantity_available:
            raise HTTPException(409, detail={"code": "insufficient_quantity",
                                             "message": f"Only {item.listing.quantity_available} left."})
        item.quantity = quantity
    db.commit()
    db.refresh(c)
    return cart_out(c)


@router.delete("/cart")
def clear_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _cart(db, user)
    c.items.clear()
    db.commit()
    return cart_out(c)


# ------------------------------------------------------------------ checkout & orders
class CheckoutIn(BaseModel):
    payment_method: str = "knet"
    coupon_code: str | None = None
    idempotency_key: str = Field(default_factory=lambda: str(uuid.uuid4()), min_length=8, max_length=80)
    return_url: str = "/app/#/orders"


@router.post("/checkout")
def checkout(body: CheckoutIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    res = order_svc.checkout(db, user, payment_method=body.payment_method, idempotency_key=body.idempotency_key,
                             coupon_code=body.coupon_code, return_url=body.return_url)
    order, pay = res["order"], res["payment"]
    return {"order": order_out(order), "replayed": res["replayed"],
            "payment": ({"provider": pay.provider, "provider_ref": pay.provider_ref, "status": pay.status,
                         "redirect_url": pay.raw.get("redirect_url")} if pay else None)}


@router.get("/orders")
def my_orders(user: User = Depends(current_user), db: Session = Depends(get_db), status: str | None = None):
    q = select(Order).where(Order.user_id == user.id).order_by(Order.id.desc())
    if status == "active":
        q = q.where(Order.status.in_(("pending_payment", "paid", "confirmed", "ready")))
    elif status == "past":
        q = q.where(Order.status.notin_(("pending_payment", "paid", "confirmed", "ready")))
    return {"data": [order_out(o) for o in db.scalars(q.limit(100))]}


def _own_order(db: Session, user: User, order_id: int) -> Order:
    o = db.get(Order, order_id)
    if not o or o.user_id != user.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Order not found"})
    return o


@router.get("/orders/{order_id}")
def order_detail(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _own_order(db, user, order_id)
    d = order_out(o)
    from ..models import OrderStatusHistory
    d["timeline"] = [{"status": h.to_status, "at": iso(h.created_at), "note": h.note}
                     for h in db.scalars(select(OrderStatusHistory).where(OrderStatusHistory.order_id == o.id)
                                         .order_by(OrderStatusHistory.id))]
    d["can_review"] = o.status == "collected" and not db.scalar(select(Review).where(Review.order_id == o.id))
    return d


@router.get("/orders/{order_id}/qr.svg")
def order_qr(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    import io

    import segno
    from fastapi.responses import Response
    o = _own_order(db, user, order_id)
    if o.status not in ("paid", "confirmed", "ready"):
        raise HTTPException(409, detail={"code": "no_qr", "message": "QR available only for confirmed orders"})
    buf = io.BytesIO()
    segno.make(f"FOODSAVE:{o.code}:{o.pickup.qr_token}", error="m").save(buf, kind="svg", scale=8, dark="#064E3B")
    return Response(buf.getvalue(), media_type="image/svg+xml")


class CancelIn(BaseModel):
    reason: str = Field("customer_request", max_length=200)


@router.post("/orders/{order_id}/cancel")
def cancel(order_id: int, body: CancelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _own_order(db, user, order_id)
    return order_out(order_svc.cancel_order(db, o, user, body.reason))


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field("", max_length=1000)


@router.post("/orders/{order_id}/review")
def review(order_id: int, body: ReviewIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    o = _own_order(db, user, order_id)
    if o.status != "collected":
        raise HTTPException(409, detail={"code": "not_collected", "message": "You can review after collecting."})
    if db.scalar(select(Review).where(Review.order_id == o.id)):
        raise HTTPException(409, detail={"code": "already_reviewed", "message": "Already reviewed."})
    db.add(Review(order_id=o.id, user_id=user.id, merchant_id=o.merchant_id, rating=body.rating, comment=body.comment))
    db.flush()
    avg, cnt = db.execute(select(func.avg(Review.rating), func.count(Review.id))
                          .where(Review.merchant_id == o.merchant_id, Review.is_hidden.is_(False))).one()
    m = o.merchant
    m.rating_avg, m.rating_count = float(avg or 0), int(cnt)
    from ..services.engagement import award_points
    award_points(db, user.id, 5, "review", o.id)
    db.commit()
    return {"message": "Thanks for your review!", "merchant_rating": round(m.rating_avg, 1)}


# ------------------------------------------------------------------ notifications
@router.get("/notifications")
def notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ns = db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.id.desc())
                    .limit(50)).all()
    unread = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id,
                                                                 Notification.read_at.is_(None)))
    return {"unread": unread, "data": [{"id": n.id, "kind": n.kind, "title_en": n.title_en, "title_ar": n.title_ar,
                                        "body_en": n.body_en, "body_ar": n.body_ar, "data": n.data,
                                        "read": bool(n.read_at), "created_at": iso(n.created_at)} for n in ns]}


@router.post("/notifications/read-all")
def read_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))):
        n.read_at = utcnow()
    db.commit()
    return {"unread": 0}


class PrefsIn(BaseModel):
    push_enabled: bool | None = None
    email_enabled: bool | None = None
    sms_enabled: bool | None = None
    nearby_alerts: bool | None = None
    nearby_radius_km: float | None = Field(None, gt=0, le=50)
    favorite_merchant_alerts: bool | None = None
    categories: list[str] | None = None
    price_threshold_fils: int | None = Field(None, ge=0)
    max_per_day: int | None = Field(None, ge=0, le=20)
    quiet_start: str | None = Field(None, pattern=r"^\d{2}:\d{2}$")
    quiet_end: str | None = Field(None, pattern=r"^\d{2}:\d{2}$")


def prefs_out(p):
    return {k: getattr(p, k) for k in ("push_enabled", "email_enabled", "sms_enabled", "nearby_alerts",
                                       "nearby_radius_km", "favorite_merchant_alerts", "categories",
                                       "price_threshold_fils", "max_per_day", "quiet_start", "quiet_end")}


@router.get("/notification-preferences")
def get_prefs(user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = prefs_for(db, user.id)
    db.commit()
    return prefs_out(p)


@router.put("/notification-preferences")
def put_prefs(body: PrefsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = prefs_for(db, user.id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    db.commit()
    return prefs_out(p)


class DeviceIn(BaseModel):
    token: str = Field(min_length=10, max_length=255)
    platform: str = Field(pattern="^(android|ios|web)$")


@router.post("/devices")
def register_device(body: DeviceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.scalar(select(DeviceToken).where(DeviceToken.token == body.token))
    if d:
        d.user_id, d.platform = user.id, body.platform
    else:
        db.add(DeviceToken(user_id=user.id, token=body.token, platform=body.platform))
    db.commit()
    return {"registered": True}


# ------------------------------------------------------------------ addresses
class AddressIn(BaseModel):
    label: str = Field("home", max_length=30)
    governorate_id: int | None = None
    area_id: int | None = None
    block: str | None = None
    street: str | None = None
    avenue: str | None = None
    building: str | None = None
    floor: str | None = None
    paci_number: str | None = Field(None, pattern=r"^\d{6,12}$")
    lat: float | None = Field(None, ge=28.4, le=30.2)
    lng: float | None = Field(None, ge=46.5, le=48.6)


@router.get("/addresses")
def addresses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"data": [{c.name: getattr(a, c.name) for c in Address.__table__.columns if c.name != "created_at"}
                     for a in db.scalars(select(Address).where(Address.user_id == user.id))]}


@router.post("/addresses")
def add_address(body: AddressIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = Address(user_id=user.id, **body.model_dump())
    db.add(a)
    db.commit()
    return {"id": a.id}


# ------------------------------------------------------------------ rewards & impact
@router.get("/me/rewards")
def my_rewards(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return rewards_summary(db, user)


@router.get("/me/impact")
def my_impact(user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = impact_summary(db, user_id=user.id)
    d["share_card"] = {
        "en": f"I rescued {d['meals_rescued']} meals and saved KWD {d['money_saved']['kwd']} with FoodSave Kuwait 🌱",
        "ar": f"أنقذت {d['meals_rescued']} وجبة ووفرت {d['money_saved']['kwd']} د.ك مع فود سيف الكويت 🌱",
    }
    return d


# ------------------------------------------------------------------ safety reports & support
class SafetyReportIn(BaseModel):
    listing_id: int
    order_id: int | None = None
    reason: str = Field(pattern="^(spoiled|allergen|temperature|foreign_object|mislabelled|other)$")
    details: str = Field("", max_length=2000)


@router.post("/food-safety-reports")
def report(body: SafetyReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(SurplusListing, body.listing_id):
        raise HTTPException(404, detail={"code": "not_found", "message": "Listing not found"})
    r = FoodSafetyReport(user_id=user.id, **body.model_dump())
    db.add(r)
    db.commit()
    return {"id": r.id, "message": "Thank you. Our food-safety team will investigate."}


class TicketIn(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=3, max_length=4000)
    order_id: int | None = None
    kind: str = Field("general", pattern="^(general|dispute|refund)$")


@router.post("/support-tickets")
def ticket(body: TicketIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.order_id:
        _own_order(db, user, body.order_id)
    t = SupportTicket(user_id=user.id, **body.model_dump())
    db.add(t)
    db.commit()
    return {"id": t.id, "status": t.status}
