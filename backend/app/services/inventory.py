"""Atomic inventory reservation.

Uses a conditional UPDATE (`quantity_available >= :qty`) so concurrent buyers can never
oversell, on SQLite and PostgreSQL alike, without application-level locks.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import settings
from ..models import InventoryReservation, InventoryTransaction, SurplusListing
from ..utils import utcnow


class OutOfStock(Exception):
    pass


def reserve(db: Session, user_id: int, listing_id: int, qty: int) -> InventoryReservation:
    now = utcnow()
    res = db.execute(
        update(SurplusListing)
        .where(SurplusListing.id == listing_id,
               SurplusListing.status == "active",
               SurplusListing.quantity_available >= qty,
               SurplusListing.pickup_end > now,
               SurplusListing.safe_until > now)
        .values(quantity_available=SurplusListing.quantity_available - qty)
    )
    if res.rowcount != 1:
        raise OutOfStock(listing_id)
    r = InventoryReservation(user_id=user_id, listing_id=listing_id, quantity=qty,
                             expires_at=now + timedelta(minutes=settings.reservation_ttl_minutes))
    db.add(r)
    db.add(InventoryTransaction(listing_id=listing_id, delta=-qty, reason="reserve", ref=f"user:{user_id}"))
    db.flush()
    _mark_sold_out(db, listing_id)
    return r


def release(db: Session, reservation: InventoryReservation, status: str = "released") -> None:
    if reservation.status != "active":
        return
    reservation.status = status
    db.execute(update(SurplusListing).where(SurplusListing.id == reservation.listing_id)
               .values(quantity_available=SurplusListing.quantity_available + reservation.quantity))
    # A listing that was sold out becomes active again only if still within its safe window
    lst = db.get(SurplusListing, reservation.listing_id)
    db.refresh(lst)
    now = utcnow()
    if lst.status == "sold_out" and lst.quantity_available > 0 and lst.pickup_end > now and lst.safe_until > now:
        lst.status, lst.status_reason = "active", None
    db.add(InventoryTransaction(listing_id=reservation.listing_id, delta=reservation.quantity, reason="release",
                                ref=f"reservation:{reservation.id}"))


def _mark_sold_out(db: Session, listing_id: int) -> None:
    db.execute(update(SurplusListing)
               .where(SurplusListing.id == listing_id, SurplusListing.quantity_available <= 0,
                      SurplusListing.status == "active")
               .values(status="sold_out", status_reason="inventory exhausted"))


def expire_reservations(db: Session) -> int:
    """Scheduler job: return stock from unpaid reservations past their TTL."""
    from ..models import Order

    n = 0
    for r in db.scalars(select(InventoryReservation).where(InventoryReservation.status == "active",
                                                           InventoryReservation.expires_at <= utcnow())):
        release(db, r, status="expired")
        if r.order_id:
            order = db.get(Order, r.order_id)
            if order and order.status == "pending_payment":
                order.status = "expired"
        n += 1
    db.commit()
    return n
