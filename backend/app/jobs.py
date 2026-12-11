"""Scheduled jobs (run every minute by the scheduler container, or `python -m app.jobs`)."""
from __future__ import annotations

import time
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import SessionLocal
from .models import Order
from .services.engagement import notify
from .services.inventory import expire_reservations
from .services.safety import auto_disable_listings
from .utils import utcnow


def remind_collections(db: Session) -> int:
    """Remind customers 30 minutes before their pickup deadline (once)."""
    from .models import Notification
    now = utcnow()
    n = 0
    for o in db.scalars(select(Order).where(Order.status.in_(("paid", "confirmed", "ready")),
                                            Order.pickup_deadline > now,
                                            Order.pickup_deadline <= now + timedelta(minutes=30))):
        already = db.scalar(select(Notification).where(Notification.user_id == o.user_id,
                                                       Notification.kind == "pickup_reminder",
                                                       Notification.data["order_id"].as_integer() == o.id))
        if already:
            continue
        notify(db, o.user_id, "pickup_reminder", ("Pickup closes soon", "موعد الاستلام ينتهي قريباً"),
               (f"Collect order {o.code} within 30 minutes.", f"استلم الطلب {o.code} خلال ٣٠ دقيقة."),
               {"order_id": o.id})
        n += 1
    db.commit()
    return n


def run_all(db: Session | None = None) -> dict:
    own = db is None
    db = db or SessionLocal()
    try:
        return {"reservations_expired": expire_reservations(db), "listings": auto_disable_listings(db),
                "pickup_reminders": remind_collections(db)}
    finally:
        if own:
            db.close()


if __name__ == "__main__":
    import sys
    loop = "--loop" in sys.argv
    while True:
        print(run_all(), flush=True)
        if not loop:
            break
        time.sleep(60)
