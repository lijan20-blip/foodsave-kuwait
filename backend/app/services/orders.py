"""Order lifecycle: checkout, payment confirmation, pickup redemption, cancellation/refund."""
from __future__ import annotations

import secrets
import string

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import (
    Cart, Coupon, InventoryReservation, Order, OrderItem, OrderStatusHistory, Payment, PickupCode, Referral, Refund,
    SurplusListing, User, WebhookEvent,
)
from . import inventory
from .engagement import award_points, notify, record_order_impact
from .payments import gateway
from ..utils import fils_to_kwd, utcnow

ALNUM = string.ascii_uppercase + string.digits


def _err(status: int, code: str, message: str, **extra):
    raise HTTPException(status, detail={"code": code, "message": message, **extra})


def set_status(db: Session, order: Order, to: str, actor_id: int | None = None, note: str | None = None):
    db.add(OrderStatusHistory(order_id=order.id, from_status=order.status, to_status=to, actor_id=actor_id, note=note))
    order.status = to


def apply_coupon(db: Session, user: User, code: str | None, subtotal: int) -> tuple[Coupon | None, int]:
    if not code:
        return None, 0
    c = db.scalar(select(Coupon).where(func.upper(Coupon.code) == code.strip().upper(), Coupon.is_active.is_(True)))
    now = utcnow()
    if not c or (c.starts_at and c.starts_at > now) or (c.ends_at and c.ends_at < now):
        _err(422, "coupon_invalid", "This promo code is not valid.")
    if c.max_uses is not None and c.used_count >= c.max_uses:
        _err(422, "coupon_exhausted", "This promo code has reached its usage limit.")
    if subtotal < c.min_order_fils:
        _err(422, "coupon_min_order", f"Minimum order for this code is KWD {fils_to_kwd(c.min_order_fils)}.")
    used = db.scalar(select(func.count(Order.id)).where(Order.user_id == user.id, Order.coupon_id == c.id,
                                                        Order.status.notin_(("cancelled", "expired"))))
    if used >= c.per_user_limit:
        _err(422, "coupon_used", "You have already used this promo code.")
    disc = subtotal * c.value // 100 if c.kind == "percent" else c.value
    if c.max_discount_fils:
        disc = min(disc, c.max_discount_fils)
    return c, min(disc, subtotal)


def checkout(db: Session, user: User, *, payment_method: str, idempotency_key: str, coupon_code: str | None,
             return_url: str) -> dict:
    existing = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
    if existing:
        if existing.user_id != user.id:
            _err(409, "idempotency_conflict", "Idempotency key already used.")
        pay = db.scalar(select(Payment).where(Payment.order_id == existing.id).order_by(Payment.id.desc()))
        return {"order": existing, "payment": pay, "replayed": True}

    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    if not cart or not cart.items:
        _err(422, "cart_empty", "Your cart is empty.")
    if payment_method not in ("knet", "card", "apple_pay", "google_pay", "cash"):
        _err(422, "invalid_method", "Unsupported payment method.")
    if payment_method == "cash":
        from ..models import ApplicationSetting
        s = db.get(ApplicationSetting, "cash_on_pickup_enabled")
        if not (s and s.value.get("enabled")):
            _err(422, "cash_disabled", "Cash on pickup is not enabled.")

    merchants = {i.listing.merchant_id for i in cart.items}
    if len(merchants) != 1:
        _err(422, "multiple_merchants", "Orders can contain items from one merchant only.")

    reservations: list[InventoryReservation] = []
    try:
        for item in cart.items:
            try:
                reservations.append(inventory.reserve(db, user.id, item.listing_id, item.quantity))
            except inventory.OutOfStock:
                db.rollback()
                l = db.get(SurplusListing, item.listing_id)
                _err(409, "out_of_stock", f"Sorry, '{l.title_en}' is no longer available in that quantity.",
                     listing_id=item.listing_id, available=l.quantity_available if l.status == "active" else 0)

        listings = [db.get(SurplusListing, r.listing_id) for r in reservations]
        subtotal = sum(l.price_fils * r.quantity for l, r in zip(listings, reservations))
        original = sum(l.original_price_fils * r.quantity for l, r in zip(listings, reservations))
        coupon, disc = apply_coupon(db, user, coupon_code, subtotal)
        total = subtotal - disc
        merchant = listings[0].merchant
        bps = merchant.commission_bps if merchant.commission_bps is not None else settings.platform_commission_bps
        order = Order(
            code="FS-" + "".join(secrets.choice(ALNUM) for _ in range(6)), user_id=user.id, merchant_id=merchant.id,
            branch_id=listings[0].branch_id, subtotal_fils=subtotal, discount_fils=disc, total_fils=total,
            savings_fils=original - total, commission_fils=total * bps // 10000,
            coupon_id=coupon.id if coupon else None, payment_method=payment_method, idempotency_key=idempotency_key,
            pickup_deadline=min(l.pickup_end for l in listings),
        )
        db.add(order)
        db.flush()
        for l, r in zip(listings, reservations):
            db.add(OrderItem(order_id=order.id, listing_id=l.id, title_en=l.title_en, title_ar=l.title_ar,
                             quantity=r.quantity, unit_price_fils=l.price_fils, original_unit_fils=l.original_price_fils,
                             est_weight_kg=l.est_weight_kg))
            r.order_id = order.id
        db.add(OrderStatusHistory(order_id=order.id, from_status=None, to_status="pending_payment", actor_id=user.id))
        payment = None
        if payment_method == "cash" or total == 0:
            _confirm_order(db, order, paid=(total == 0))
            if total == 0:
                order.payment_method = "free"
        else:
            sess = gateway().create_session(order_code=order.code, amount_fils=total, method=payment_method,
                                            return_url=return_url)
            payment = Payment(order_id=order.id, provider=gateway().name, provider_ref=sess["provider_ref"],
                              method=payment_method, amount_fils=total, idempotency_key=f"{idempotency_key}:pay",
                              raw={"redirect_url": sess["redirect_url"]})
            db.add(payment)
        cart.items.clear()
        db.commit()
        db.refresh(order)
        return {"order": order, "payment": payment, "replayed": False}
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise


def _confirm_order(db: Session, order: Order, paid: bool):
    for r in db.scalars(select(InventoryReservation).where(InventoryReservation.order_id == order.id,
                                                           InventoryReservation.status == "active")):
        r.status = "converted"
    if paid:
        order.paid_at = utcnow()
    set_status(db, order, "paid" if paid else "confirmed")
    if not order.pickup:
        db.add(PickupCode(order_id=order.id, pin=f"{secrets.randbelow(10**6):06d}", qr_token=secrets.token_urlsafe(24)))
    if order.coupon_id:
        c = db.get(Coupon, order.coupon_id)
        c.used_count += 1
    notify(db, order.user_id, "order_confirmed", ("Order confirmed", "تم تأكيد الطلب"),
           (f"Order {order.code} is confirmed. Show your QR code at pickup.",
            f"تم تأكيد الطلب {order.code}. اعرض رمز QR عند الاستلام."), {"order_id": order.id})
    notify(db, order.merchant.owner_id, "merchant_new_order", ("New rescue order", "طلب إنقاذ جديد"),
           (f"Order {order.code} — KWD {fils_to_kwd(order.total_fils)}",
            f"الطلب {order.code} — {fils_to_kwd(order.total_fils)} د.ك"), {"order_id": order.id})


def process_webhook(db: Session, provider: str, payload: dict) -> dict:
    """Idempotent: each provider event is processed exactly once."""
    event_id = payload.get("event_id")
    if not event_id:
        _err(400, "bad_payload", "Missing event_id")
    if db.scalar(select(WebhookEvent).where(WebhookEvent.provider == provider, WebhookEvent.event_id == event_id)):
        return {"status": "duplicate_ignored"}
    db.add(WebhookEvent(provider=provider, event_id=event_id, payload=payload))
    pay = db.scalar(select(Payment).where(Payment.provider_ref == payload.get("provider_ref")))
    if not pay:
        db.commit()
        return {"status": "unknown_payment"}
    order = db.get(Order, pay.order_id)
    status = payload.get("status")
    result = "noop"
    if status == "CAPTURED" and pay.status != "captured":
        pay.status, pay.updated_at = "captured", utcnow()
        if order.status == "pending_payment":
            _confirm_order(db, order, paid=True)
            result = "order_paid"
        else:
            # Payment arrived after the reservation expired/cancelled: refund automatically.
            ref = gateway().refund(provider_ref=pay.provider_ref, amount_fils=pay.amount_fils)
            pay.status = "refunded"
            db.add(Refund(order_id=order.id, payment_id=pay.id, amount_fils=pay.amount_fils,
                          reason="late payment after reservation expired", status=ref["status"]))
            result = "auto_refunded"
    elif status in ("FAILED", "CANCELLED") and pay.status == "initiated":
        pay.status = "failed"
        for r in db.scalars(select(InventoryReservation).where(InventoryReservation.order_id == order.id)):
            inventory.release(db, r)
        set_status(db, order, "cancelled", note="payment failed")
        order.cancelled_at = utcnow()
        result = "order_cancelled"
    db.commit()
    return {"status": result, "order_code": order.code}


def redeem_pickup(db: Session, merchant_id: int, actor: User, *, order_code: str | None, pin: str | None,
                  qr_payload: str | None) -> Order:
    token = None
    if qr_payload:
        parts = qr_payload.split(":")
        if len(parts) != 3 or parts[0] != "FOODSAVE":
            _err(422, "invalid_qr", "Unrecognised QR code.")
        order_code, token = parts[1], parts[2]
    order = db.scalar(select(Order).where(Order.code == (order_code or "").upper()))
    if not order or order.merchant_id != merchant_id:
        _err(404, "order_not_found", "Order not found for this merchant.")
    if order.status == "collected":
        _err(409, "already_collected", "This order has already been collected.")
    if order.status not in ("paid", "confirmed", "ready"):
        _err(409, "not_collectable", f"Order is {order.status} and cannot be collected.")
    pc = order.pickup
    if pc.failed_attempts >= 5:
        _err(423, "pickup_locked", "Too many wrong codes. Contact support.")
    ok = (token and secrets.compare_digest(token, pc.qr_token)) or (pin and secrets.compare_digest(pin, pc.pin))
    if not ok:
        pc.failed_attempts += 1
        db.commit()
        _err(400, "invalid_code", "Incorrect PIN or QR code.")
    now = utcnow()
    pc.redeemed_at, pc.redeemed_by = now, actor.id
    if order.payment_method == "cash":
        order.paid_at = now
    order.collected_at = now
    set_status(db, order, "collected", actor.id)
    record_order_impact(db, order)
    meals = sum(i.quantity for i in order.items)
    award_points(db, order.user_id, 10 * meals, "order_collected", order.id)
    ref = db.scalar(select(Referral).where(Referral.referee_id == order.user_id, Referral.rewarded_at.is_(None)))
    if ref:
        ref.rewarded_at = now
        award_points(db, ref.referrer_id, 50, "referral", order.id)
        award_points(db, order.user_id, 25, "referral_welcome", order.id)
    notify(db, order.user_id, "order_collected", ("Thanks for rescuing food!", "شكراً لإنقاذك الطعام!"),
           (f"You saved KWD {fils_to_kwd(order.savings_fils)} and earned {10 * meals} points.",
            f"وفرت {fils_to_kwd(order.savings_fils)} د.ك وحصلت على {10 * meals} نقطة."), {"order_id": order.id})
    db.commit()
    db.refresh(order)
    return order


def cancel_order(db: Session, order: Order, actor: User, reason: str, by_admin: bool = False) -> Order:
    if order.status not in ("pending_payment", "paid", "confirmed", "ready"):
        _err(409, "not_cancellable", f"Order is {order.status} and cannot be cancelled.")
    now = utcnow()
    if not by_admin and order.status in ("paid", "ready") and order.pickup_deadline <= now:
        _err(409, "window_passed", "The pickup window has passed; contact support.")
    for r in db.scalars(select(InventoryReservation).where(InventoryReservation.order_id == order.id)):
        if r.status == "active":
            inventory.release(db, r)
        elif r.status == "converted":
            r.status = "active"  # temporarily reopen so release() returns the stock
            inventory.release(db, r)
    pay = db.scalar(select(Payment).where(Payment.order_id == order.id, Payment.status == "captured"))
    if pay:
        res = gateway().refund(provider_ref=pay.provider_ref, amount_fils=pay.amount_fils)
        pay.status = "refunded"
        db.add(Refund(order_id=order.id, payment_id=pay.id, amount_fils=pay.amount_fils, reason=reason,
                      status=res["status"], created_by=actor.id))
        set_status(db, order, "refunded", actor.id, reason)
        notify(db, order.user_id, "refund_processed", ("Refund processed", "تمت معالجة الاسترداد"),
               (f"KWD {fils_to_kwd(pay.amount_fils)} for order {order.code} is on its way back to you.",
                f"سيتم إرجاع {fils_to_kwd(pay.amount_fils)} د.ك للطلب {order.code}."), {"order_id": order.id})
    else:
        if pay is None:
            for p in db.scalars(select(Payment).where(Payment.order_id == order.id, Payment.status == "initiated")):
                p.status = "failed"
        set_status(db, order, "cancelled", actor.id, reason)
    order.cancelled_at = now
    db.commit()
    db.refresh(order)
    return order
