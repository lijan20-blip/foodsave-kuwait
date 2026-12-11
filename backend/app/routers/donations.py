"""Charity & donation module. Enabled only when the `donations_enabled` application setting is on
(after regulatory, food-safety and charity requirements are confirmed — see docs/COMPLIANCE.md)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import (
    ApplicationSetting, Charity, Donation, DonationCollection, InventoryTransaction, SurplusListing,
    SustainabilityMetric, User,
)
from ..security import current_user, merchant_for_user, require
from ..serializers import listing_out
from ..services.engagement import notify
from ..utils import iso, normalize_kw_phone, utcnow

router = APIRouter(prefix="/api/v1", tags=["donations"])


def donations_enabled(db: Session = Depends(get_db)):
    s = db.get(ApplicationSetting, "donations_enabled")
    if not (s and s.value.get("enabled")):
        raise HTTPException(403, detail={"code": "donations_disabled",
                                         "message": "Donations are not enabled on this platform yet."})


class CharityIn(BaseModel):
    name_en: str = Field(min_length=2)
    name_ar: str = Field(min_length=2)
    license_number: str = Field(min_length=3)
    contact_phone: str
    governorate_id: int | None = None


@router.post("/charities/register")
def register_charity(body: CharityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if db.scalar(select(Charity).where(Charity.user_id == user.id)):
        raise HTTPException(409, detail={"code": "exists", "message": "Charity already registered"})
    phone = normalize_kw_phone(body.contact_phone)
    if not phone:
        raise HTTPException(422, detail={"code": "invalid_phone", "message": "Invalid phone"})
    c = Charity(user_id=user.id, name_en=body.name_en, name_ar=body.name_ar, license_number=body.license_number,
                contact_phone=phone, governorate_id=body.governorate_id)
    user.role = "charity" if user.role == "customer" else user.role
    db.add(c)
    db.commit()
    return {"id": c.id, "status": c.status}


def _charity(db: Session, user: User) -> Charity:
    c = db.scalar(select(Charity).where(Charity.user_id == user.id))
    if not c or c.status != "approved":
        raise HTTPException(403, detail={"code": "charity_not_verified", "message": "Verified charity account required"})
    return c


@router.get("/donations/available", dependencies=[Depends(donations_enabled), Depends(require("donations.request"))])
def available(db: Session = Depends(get_db)):
    now = utcnow()
    ls = db.scalars(select(SurplusListing).where(SurplusListing.donation_eligible.is_(True),
                                                 SurplusListing.status == "active",
                                                 SurplusListing.quantity_available > 0,
                                                 SurplusListing.pickup_end > now)).all()
    return {"data": [listing_out(l) for l in ls]}


class DonationReq(BaseModel):
    listing_id: int
    quantity: int = Field(ge=1, le=500)
    safety_acknowledged: bool


@router.post("/donations", dependencies=[Depends(donations_enabled), Depends(require("donations.request"))])
def request_donation(body: DonationReq, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _charity(db, user)
    if not body.safety_acknowledged:
        raise HTTPException(422, detail={"code": "ack_required", "message": "Food-safety handling acknowledgement required"})
    l = db.get(SurplusListing, body.listing_id)
    if not l or not l.donation_eligible:
        raise HTTPException(404, detail={"code": "not_found", "message": "Listing not available for donation"})
    res = db.execute(update(SurplusListing).where(SurplusListing.id == l.id, SurplusListing.status == "active",
                                                  SurplusListing.quantity_available >= body.quantity)
                     .values(quantity_available=SurplusListing.quantity_available - body.quantity))
    if res.rowcount != 1:
        raise HTTPException(409, detail={"code": "out_of_stock", "message": "Not enough quantity available"})
    d = Donation(listing_id=l.id, merchant_id=l.merchant_id, charity_id=c.id, quantity=body.quantity,
                 safety_ack_at=utcnow(), pickup_at=l.pickup_end)
    db.add(d)
    db.add(InventoryTransaction(listing_id=l.id, delta=-body.quantity, reason="donate", ref=f"charity:{c.id}"))
    notify(db, l.merchant.owner_id, "donation_request", ("New donation request", "طلب تبرع جديد"),
           (f"{c.name_en} requested {body.quantity} × {l.title_en}", f"{c.name_ar} طلبت {body.quantity} × {l.title_ar}"))
    db.commit()
    return {"id": d.id, "status": d.status}


@router.get("/donations/mine")
def my_donations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.scalar(select(Charity).where(Charity.user_id == user.id))
    if c:
        q = select(Donation).where(Donation.charity_id == c.id)
    else:
        m = merchant_for_user(db, user)
        q = select(Donation).where(Donation.merchant_id == m.id)
    return {"data": [{"id": d.id, "listing_id": d.listing_id, "quantity": d.quantity, "status": d.status,
                      "pickup_at": iso(d.pickup_at), "created_at": iso(d.created_at)}
                     for d in db.scalars(q.order_by(Donation.id.desc()))]}


@router.post("/donations/{donation_id}/approve", dependencies=[Depends(donations_enabled), Depends(require("merchant.manage"))])
def approve(donation_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    d = db.get(Donation, donation_id)
    if not d or d.merchant_id != m.id or d.status != "requested":
        raise HTTPException(404)
    d.status = "approved"
    db.commit()
    return {"id": d.id, "status": d.status}


@router.post("/donations/{donation_id}/collect", dependencies=[Depends(donations_enabled), Depends(require("merchant.manage", "pickup.redeem"))])
def collect(donation_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    d = db.get(Donation, donation_id)
    if not d or d.merchant_id != m.id or d.status != "approved":
        raise HTTPException(409, detail={"code": "invalid_state", "message": "Donation must be approved first"})
    l = db.get(SurplusListing, d.listing_id)
    d.status = "collected"
    db.add(DonationCollection(donation_id=d.id, collected_qty=d.quantity, confirmed_by=user.id))
    w = round(d.quantity * l.est_weight_kg, 3)
    db.add(SustainabilityMetric(donation_id=d.id, merchant_id=m.id, governorate_id=l.branch.governorate_id,
                                meals=d.quantity, weight_kg=w, co2e_kg=round(w * settings.co2e_kg_per_kg_food, 3)))
    db.commit()
    return {"id": d.id, "status": d.status}
