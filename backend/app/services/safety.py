"""Food-safety eligibility rules. Safety takes priority over sales metrics.

These are platform rules, not a substitute for Kuwait PAFN requirements. See docs/COMPLIANCE.md.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import ALLERGENS, DIETARY, LISTING_TYPES, STORAGE, Merchant, SurplusListing
from ..utils import utcnow

# Maximum hours a ready-to-eat item may be offered after preparation, by storage mode.
MAX_HOURS_SINCE_PREP = {"hot_held": 4, "ambient": 6, "chilled": 48, "frozen": 24 * 30}
BANNED_KEYWORDS = ("leftover from plate", "plate leftover", "half eaten", "partially eaten", "returned food", "بقايا صحون")


class SafetyError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def validate_listing_payload(data: dict, merchant: Merchant, now: datetime | None = None) -> None:
    """Raise SafetyError when a listing must not be published."""
    now = now or utcnow()
    if merchant.status != "approved":
        raise SafetyError("merchant_not_verified", "Only verified merchants can publish food offers.")
    if not merchant.safety_declared_at:
        raise SafetyError("no_safety_declaration", "Merchant food-safety declaration is required.")
    if data.get("listing_type", "single") not in LISTING_TYPES:
        raise SafetyError("invalid_type", "Unknown listing type.")
    if data.get("storage", "ambient") not in STORAGE:
        raise SafetyError("invalid_storage", "Unknown storage mode.")
    if not data.get("safety_confirmed"):
        raise SafetyError("safety_not_confirmed", "You must confirm the food is safe, properly stored and not plate leftovers.")
    if not data.get("allergens_declared"):
        raise SafetyError("allergens_required", "Allergen information is mandatory. Declare allergens or confirm none.")
    bad = [a for a in data.get("allergens", []) if a not in ALLERGENS]
    if bad:
        raise SafetyError("invalid_allergen", f"Unknown allergens: {', '.join(bad)}")
    bad = [d for d in data.get("dietary", []) if d not in DIETARY]
    if bad:
        raise SafetyError("invalid_dietary", f"Unknown dietary tags: {', '.join(bad)}")
    text = f"{data.get('title_en','')} {data.get('description_en','')} {data.get('title_ar','')}".lower()
    if any(k in text for k in BANNED_KEYWORDS):
        raise SafetyError("ineligible_food", "Plate leftovers or previously served food cannot be listed.")

    original, price = int(data["original_price_fils"]), int(data["price_fils"])
    if price > original:
        raise SafetyError("price_above_original", "Rescue price cannot exceed the original price.")
    if original <= 0 or (price <= 0 and data.get("listing_type") != "donation"):
        raise SafetyError("invalid_price", "Prices must be positive (free items must use the donation type).")
    if int(data.get("min_price_fils") or 0) > price and data.get("listing_type") != "donation":
        raise SafetyError("below_min_price", "Price is below the merchant's minimum acceptable price.")
    if int(data["quantity"]) <= 0:
        raise SafetyError("invalid_quantity", "Quantity must be at least 1.")

    ps, pe, su = data["pickup_start"], data["pickup_end"], data["safe_until"]
    if pe <= ps:
        raise SafetyError("invalid_window", "Pickup end must be after pickup start.")
    if pe <= now:
        raise SafetyError("window_passed", "Pickup window has already ended.")
    if su <= now:
        raise SafetyError("expired", "The safe-consumption deadline has passed.")
    if pe > su:
        raise SafetyError("window_after_safe", "Pickup must end before the safe-consumption deadline.")
    if data.get("date_label_type") == "use_by" and data.get("date_label_value") and data["date_label_value"] < pe:
        raise SafetyError("use_by_passed", "Items past their use-by date cannot be sold or donated.")
    prepared = data.get("prepared_at")
    if prepared:
        limit = MAX_HOURS_SINCE_PREP[data.get("storage", "ambient")]
        if su - prepared > timedelta(hours=limit):
            raise SafetyError("too_long_since_prep",
                              f"For {data.get('storage')} food, the safe deadline may be at most {limit}h after preparation.")


def listing_is_purchasable(listing: SurplusListing, now: datetime | None = None) -> tuple[bool, str | None]:
    now = now or utcnow()
    if listing.status != "active":
        return False, listing.status
    if listing.quantity_available <= 0:
        return False, "sold_out"
    if listing.pickup_end <= now or listing.safe_until <= now:
        return False, "expired"
    if listing.merchant.status != "approved":
        return False, "merchant_inactive"
    return True, None


def auto_disable_listings(db: Session, now: datetime | None = None) -> dict:
    """Scheduler job: expire, mark sold-out, and publish scheduled listings."""
    now = now or utcnow()
    expired = db.execute(
        update(SurplusListing)
        .where(SurplusListing.status.in_(("active", "scheduled")),
               (SurplusListing.pickup_end <= now) | (SurplusListing.safe_until <= now))
        .values(status="expired", status_reason="collection window or safe deadline passed")
    ).rowcount
    sold = db.execute(
        update(SurplusListing)
        .where(SurplusListing.status == "active", SurplusListing.quantity_available <= 0)
        .values(status="sold_out", status_reason="inventory exhausted")
    ).rowcount
    published = 0
    for lst in db.scalars(select(SurplusListing).where(SurplusListing.status == "scheduled",
                                                       SurplusListing.publish_at <= now)):
        lst.status, lst.published_at = "active", now
        published += 1
    db.commit()
    return {"expired": expired, "sold_out": sold, "published": published}
