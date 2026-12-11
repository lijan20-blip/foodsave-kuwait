"""Merchant portal API: onboarding, branches, listings, orders, pickup, analytics, AI tools."""
from __future__ import annotations

import csv
import io
import secrets
import uuid
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import BASE_DIR
from ..db import get_db
from ..models import (
    AiRecommendation, Category, InventoryTransaction, ListingAllergen, Merchant, MerchantBranch, MerchantDocument,
    MerchantStaff, Order, OrderItem, PriceHistory, Review, SurplusListing, User,
)
from ..security import audit, current_user, hash_password, merchant_for_user, require
from ..serializers import branch_out, listing_out, merchant_out, order_out
from ..services import orders as order_svc
from ..services.engagement import fan_out_new_listing, impact_summary
from ..services.safety import SafetyError, validate_listing_payload
from ..utils import fils_to_kwd, iso, money, normalize_kw_phone, parse_dt, utcnow

router = APIRouter(prefix="/api/v1/merchant", tags=["merchant"])
MERCHANT_CATEGORIES = ("restaurant", "supermarket", "grocery", "bakery", "hotel", "cafe", "catering", "cloud_kitchen",
                       "supplier", "hypermarket", "cooperative")


class MerchantRegisterIn(BaseModel):
    name_en: str = Field(min_length=2, max_length=150)
    name_ar: str = Field(min_length=2, max_length=150)
    category: str
    commercial_registration: str = Field(min_length=3, max_length=40)
    food_license_number: str = Field(min_length=3, max_length=40)
    representative_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str
    settlement_iban: str | None = Field(None, pattern=r"^KW\d{2}[A-Z]{4}\d{22}$")
    accept_agreement: bool
    food_safety_declaration: bool
    branch: dict  # {name_en,name_ar,governorate_id,area_id,block,street,building,lat,lng,collection_instructions}


@router.post("/register")
def register_merchant(body: MerchantRegisterIn, request: Request, user: User = Depends(current_user),
                      db: Session = Depends(get_db)):
    if body.category not in MERCHANT_CATEGORIES:
        raise HTTPException(422, detail={"code": "invalid_category", "message": "Unknown business category"})
    if not (body.accept_agreement and body.food_safety_declaration):
        raise HTTPException(422, detail={"code": "declarations_required",
                                         "message": "Merchant agreement and food-safety declaration are required."})
    phone = normalize_kw_phone(body.phone)
    if not phone:
        raise HTTPException(422, detail={"code": "invalid_phone", "message": "Invalid Kuwait phone"})
    if db.scalar(select(Merchant).where(Merchant.owner_id == user.id)):
        raise HTTPException(409, detail={"code": "exists", "message": "You already have a merchant account"})
    if db.scalar(select(Merchant).where(Merchant.commercial_registration == body.commercial_registration)):
        raise HTTPException(409, detail={"code": "duplicate_cr", "message": "This commercial registration is already registered."})
    b = body.branch
    try:
        lat, lng = float(b["lat"]), float(b["lng"])
        assert 28.4 <= lat <= 30.2 and 46.5 <= lng <= 48.6
    except Exception:  # noqa: BLE001
        raise HTTPException(422, detail={"code": "invalid_location", "message": "Branch location must be inside Kuwait"})
    now = utcnow()
    m = Merchant(owner_id=user.id, name_en=body.name_en, name_ar=body.name_ar, category=body.category,
                 commercial_registration=body.commercial_registration, food_license_number=body.food_license_number,
                 representative_name=body.representative_name, email=body.email, phone=phone,
                 settlement_iban=body.settlement_iban, agreement_accepted_at=now, safety_declared_at=now)
    db.add(m)
    db.flush()
    db.add(MerchantBranch(merchant_id=m.id, name_en=b.get("name_en") or body.name_en,
                          name_ar=b.get("name_ar") or body.name_ar, governorate_id=int(b["governorate_id"]),
                          area_id=b.get("area_id"), block=b.get("block"), street=b.get("street"),
                          building=b.get("building"), lat=lat, lng=lng,
                          collection_instructions=b.get("collection_instructions")))
    if user.role == "customer":
        user.role = "merchant"
    audit(db, user, "merchant.registered", "merchant", m.id, {}, request)
    db.commit()
    db.refresh(m)
    return merchant_out(m, full=True)


ALLOWED_DOCS = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}


@router.post("/documents")
async def upload_document(doc_type: str = Form(...), file: UploadFile = File(...), user: User = Depends(current_user),
                          db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    if doc_type not in ("commercial_registration", "food_license", "civil_id", "other"):
        raise HTTPException(422, detail={"code": "invalid_type", "message": "Unknown document type"})
    ext = ALLOWED_DOCS.get(file.content_type or "")
    if not ext:
        raise HTTPException(415, detail={"code": "unsupported", "message": "Upload PDF, JPG or PNG"})
    data = await file.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, detail={"code": "too_large", "message": "Max 5 MB"})
    magic = {".pdf": b"%PDF", ".jpg": b"\xff\xd8", ".png": b"\x89PNG"}[ext]
    if not data.startswith(magic):
        raise HTTPException(415, detail={"code": "content_mismatch", "message": "File content does not match its type"})
    folder = BASE_DIR / "storage" / "private" / "merchant_docs" / str(m.id)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"  # never trust client file names
    (folder / name).write_bytes(data)
    d = MerchantDocument(merchant_id=m.id, doc_type=doc_type, file_path=str(Path("merchant_docs") / str(m.id) / name),
                         original_name=(file.filename or "upload")[:255], mime=file.content_type)
    db.add(d)
    db.commit()
    return {"id": d.id, "status": d.status}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    d = merchant_out(m, full=True)
    d["documents"] = [{"id": x.id, "doc_type": x.doc_type, "status": x.status, "name": x.original_name}
                      for x in db.scalars(select(MerchantDocument).where(MerchantDocument.merchant_id == m.id))]
    return d


class BranchIn(BaseModel):
    name_en: str
    name_ar: str
    governorate_id: int
    area_id: int | None = None
    block: str | None = None
    street: str | None = None
    building: str | None = None
    lat: float = Field(ge=28.4, le=30.2)
    lng: float = Field(ge=46.5, le=48.6)
    phone: str | None = None
    collection_instructions: str | None = None


@router.post("/branches", dependencies=[Depends(require("merchant.manage"))])
def add_branch(body: BranchIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    b = MerchantBranch(merchant_id=m.id, **body.model_dump())
    db.add(b)
    db.commit()
    db.refresh(b)
    return branch_out(b)


class StaffIn(BaseModel):
    name: str
    phone: str
    password: str = Field(min_length=8)
    staff_role: str = Field("cashier", pattern="^(manager|cashier)$")
    branch_id: int | None = None


@router.post("/staff", dependencies=[Depends(require("staff.manage"))])
def add_staff(body: StaffIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    phone = normalize_kw_phone(body.phone)
    if not phone or db.scalar(select(User).where(User.phone == phone)):
        raise HTTPException(422, detail={"code": "invalid_phone", "message": "Phone invalid or already in use"})
    u = User(name=body.name, phone=phone, password_hash=hash_password(body.password), role="merchant_staff",
             phone_verified_at=utcnow())
    db.add(u)
    db.flush()
    db.add(MerchantStaff(merchant_id=m.id, user_id=u.id, staff_role=body.staff_role, branch_id=body.branch_id))
    db.commit()
    return {"user_id": u.id}


# ------------------------------------------------------------------ listings
class ListingIn(BaseModel):
    branch_id: int
    category: str
    title_en: str = Field(min_length=2, max_length=150)
    title_ar: str = Field(min_length=2, max_length=150)
    description_en: str = Field("", max_length=2000)
    description_ar: str = Field("", max_length=2000)
    listing_type: str = "single"
    original_price_kwd: float = Field(gt=0)
    price_kwd: float = Field(ge=0)
    min_price_kwd: float = Field(0, ge=0)
    quantity: int = Field(ge=1, le=1000)
    est_weight_kg: float = Field(0.4, gt=0, le=50)
    pickup_start: str
    pickup_end: str
    safe_until: str
    prepared_at: str | None = None
    date_label_type: str = Field("none", pattern="^(none|use_by|best_before)$")
    date_label_value: str | None = None
    storage: str = "ambient"
    storage_instructions: str = ""
    ingredients: str = ""
    allergens: list[str] = []
    allergens_declared: bool = False
    dietary: list[str] = []
    donation_eligible: bool = False
    is_flash: bool = False
    image_url: str | None = None
    publish_at: str | None = None
    safety_confirmed: bool = False


@router.get("/listings", dependencies=[Depends(require("listings.manage"))])
def my_listings(status: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    q = select(SurplusListing).where(SurplusListing.merchant_id == m.id).order_by(SurplusListing.id.desc())
    if status:
        q = q.where(SurplusListing.status == status)
    return {"data": [listing_out(l) for l in db.scalars(q.limit(200))]}


@router.post("/listings", dependencies=[Depends(require("listings.manage"))])
def create_listing(body: ListingIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..utils import kwd_to_fils
    m = merchant_for_user(db, user)
    branch = db.get(MerchantBranch, body.branch_id)
    if not branch or branch.merchant_id != m.id or not branch.is_active:
        raise HTTPException(422, detail={"code": "invalid_branch", "message": "Branch not found"})
    cat = db.scalar(select(Category).where(Category.slug == body.category))
    if not cat:
        raise HTTPException(422, detail={"code": "invalid_category", "message": "Unknown category"})
    try:
        data = body.model_dump()
        data.update(
            original_price_fils=kwd_to_fils(body.original_price_kwd), price_fils=kwd_to_fils(body.price_kwd),
            min_price_fils=kwd_to_fils(body.min_price_kwd), pickup_start=parse_dt(body.pickup_start),
            pickup_end=parse_dt(body.pickup_end), safe_until=parse_dt(body.safe_until),
            prepared_at=parse_dt(body.prepared_at) if body.prepared_at else None,
            date_label_value=parse_dt(body.date_label_value) if body.date_label_value else None,
        )
    except ValueError:
        raise HTTPException(422, detail={"code": "invalid_datetime", "message": "Dates must be ISO-8601"})
    try:
        validate_listing_payload(data, m)
    except SafetyError as e:
        raise HTTPException(422, detail={"code": e.code, "message": e.message})
    now = utcnow()
    publish_at = parse_dt(body.publish_at) if body.publish_at else None
    l = SurplusListing(
        merchant_id=m.id, branch_id=branch.id, category_id=cat.id, title_en=body.title_en, title_ar=body.title_ar,
        description_en=body.description_en, description_ar=body.description_ar, listing_type=body.listing_type,
        original_price_fils=data["original_price_fils"], price_fils=data["price_fils"],
        min_price_fils=data["min_price_fils"], quantity_total=body.quantity, quantity_available=body.quantity,
        est_weight_kg=body.est_weight_kg, pickup_start=data["pickup_start"], pickup_end=data["pickup_end"],
        safe_until=data["safe_until"], prepared_at=data["prepared_at"], date_label_type=body.date_label_type,
        date_label_value=data["date_label_value"], storage=body.storage, storage_instructions=body.storage_instructions,
        ingredients=body.ingredients, allergens_declared=True, dietary=body.dietary,
        donation_eligible=body.donation_eligible, is_flash=body.is_flash, image_url=body.image_url,
        safety_confirmed_at=now, safety_confirmed_by=user.id,
        status="scheduled" if publish_at and publish_at > now else "active",
        publish_at=publish_at, published_at=None if publish_at and publish_at > now else now,
    )
    db.add(l)
    db.flush()
    for a in set(body.allergens):
        db.add(ListingAllergen(listing_id=l.id, allergen=a))
    db.add(InventoryTransaction(listing_id=l.id, delta=body.quantity, reason="publish"))
    db.add(PriceHistory(listing_id=l.id, price_fils=l.price_fils, changed_by=user.id))
    audit(db, user, "listing.created", "listing", l.id, {"status": l.status}, request)
    db.flush()
    db.refresh(l)
    alerted = fan_out_new_listing(db, l) if l.status == "active" else 0
    db.commit()
    out = listing_out(l)
    out["customers_alerted"] = alerted
    return out


class ListingPatch(BaseModel):
    price_kwd: float | None = Field(None, ge=0)
    quantity_add: int | None = Field(None, ge=-1000, le=1000)
    status: str | None = Field(None, pattern="^(active|withdrawn)$")
    is_flash: bool | None = None


@router.patch("/listings/{listing_id}", dependencies=[Depends(require("listings.manage"))])
def update_listing(listing_id: int, body: ListingPatch, request: Request, user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    from ..utils import kwd_to_fils
    m = merchant_for_user(db, user)
    l = db.get(SurplusListing, listing_id)
    if not l or l.merchant_id != m.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Listing not found"})
    if l.status == "suspended":
        raise HTTPException(423, detail={"code": "suspended", "message": "Suspended by FoodSave food-safety team."})
    if body.price_kwd is not None:
        p = kwd_to_fils(body.price_kwd)
        if p > l.original_price_fils or p < l.min_price_fils:
            raise HTTPException(422, detail={"code": "invalid_price", "message": "Price must be between minimum and original price"})
        l.price_fils = p
        db.add(PriceHistory(listing_id=l.id, price_fils=p, changed_by=user.id))
    if body.quantity_add:
        if l.quantity_available + body.quantity_add < 0:
            raise HTTPException(422, detail={"code": "invalid_quantity", "message": "Quantity cannot go below zero"})
        l.quantity_available += body.quantity_add
        l.quantity_total += max(0, body.quantity_add)
        db.add(InventoryTransaction(listing_id=l.id, delta=body.quantity_add, reason="adjust"))
        if l.quantity_available == 0 and l.status == "active":
            l.status = "sold_out"
        elif l.quantity_available > 0 and l.status == "sold_out" and l.pickup_end > utcnow():
            l.status = "active"
    if body.status == "withdrawn":
        l.status, l.status_reason = "withdrawn", "withdrawn by merchant"
    elif body.status == "active" and l.status == "withdrawn":
        if l.pickup_end <= utcnow() or l.safe_until <= utcnow():
            raise HTTPException(422, detail={"code": "expired", "message": "Cannot reactivate an expired listing"})
        l.status = "active" if l.quantity_available > 0 else "sold_out"
    if body.is_flash is not None:
        l.is_flash = body.is_flash
    audit(db, user, "listing.updated", "listing", l.id, body.model_dump(exclude_none=True), request)
    db.commit()
    return listing_out(l)


# ------------------------------------------------------------------ orders & pickup
@router.get("/orders", dependencies=[Depends(require("orders.merchant"))])
def merchant_orders(status: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    q = select(Order).where(Order.merchant_id == m.id).order_by(Order.id.desc())
    if status == "pending_collection":
        q = q.where(Order.status.in_(("paid", "confirmed", "ready")))
    elif status:
        q = q.where(Order.status == status)
    return {"data": [order_out(o, include_pickup=False) for o in db.scalars(q.limit(200))]}


@router.post("/orders/{order_id}/ready", dependencies=[Depends(require("orders.merchant"))])
def mark_ready(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..services.engagement import notify
    m = merchant_for_user(db, user)
    o = db.get(Order, order_id)
    if not o or o.merchant_id != m.id or o.status not in ("paid", "confirmed"):
        raise HTTPException(409, detail={"code": "invalid_state", "message": "Order cannot be marked ready"})
    order_svc.set_status(db, o, "ready", user.id)
    notify(db, o.user_id, "order_ready", ("Your order is ready!", "طلبك جاهز!"),
           (f"Collect order {o.code} at {o.branch.name_en}.", f"استلم الطلب {o.code} من {o.branch.name_ar}."),
           {"order_id": o.id})
    db.commit()
    return order_out(o, include_pickup=False)


class RedeemIn(BaseModel):
    order_code: str | None = None
    pin: str | None = Field(None, pattern=r"^\d{6}$")
    qr_payload: str | None = None


@router.post("/pickup/redeem", dependencies=[Depends(require("pickup.redeem"))])
def redeem(body: RedeemIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    o = order_svc.redeem_pickup(db, m.id, user, order_code=body.order_code, pin=body.pin, qr_payload=body.qr_payload)
    audit(db, user, "order.collected", "order", o.id, {}, request)
    db.commit()
    return {"message": "Order collected", "order": order_out(o, include_pickup=False)}


# ------------------------------------------------------------------ analytics
@router.get("/dashboard", dependencies=[Depends(require("orders.merchant"))])
def dashboard(days: int = 30, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    since = utcnow() - timedelta(days=days)
    today = utcnow() - timedelta(hours=24)
    done = ("collected",)
    q = select(func.count(Order.id), func.coalesce(func.sum(Order.total_fils), 0),
               func.coalesce(func.sum(Order.commission_fils), 0)).where(Order.merchant_id == m.id)
    n30, gross30, comm30 = db.execute(q.where(Order.status.in_(done), Order.collected_at >= since)).one()
    n24, gross24, _ = db.execute(q.where(Order.status.in_(done), Order.collected_at >= today)).one()
    pending = db.scalar(select(func.count(Order.id)).where(Order.merchant_id == m.id,
                                                           Order.status.in_(("paid", "confirmed", "ready"))))
    cancelled = db.scalar(select(func.count(Order.id)).where(Order.merchant_id == m.id,
                                                             Order.status.in_(("cancelled", "refunded")),
                                                             Order.created_at >= since))
    active = db.scalars(select(SurplusListing).where(SurplusListing.merchant_id == m.id,
                                                     SurplusListing.status == "active")).all()
    # daily series
    rows = db.execute(select(func.date(Order.collected_at), func.count(Order.id), func.sum(Order.total_fils))
                      .where(Order.merchant_id == m.id, Order.status == "collected", Order.collected_at >= since)
                      .group_by(func.date(Order.collected_at)).order_by(func.date(Order.collected_at))).all()
    top = db.execute(select(OrderItem.title_en, func.sum(OrderItem.quantity))
                     .join(Order, Order.id == OrderItem.order_id)
                     .where(Order.merchant_id == m.id, Order.status == "collected")
                     .group_by(OrderItem.title_en).order_by(func.sum(OrderItem.quantity).desc()).limit(5)).all()
    reviews = db.scalars(select(Review).where(Review.merchant_id == m.id).order_by(Review.id.desc()).limit(5)).all()
    pending_ai = db.scalar(select(func.count(AiRecommendation.id)).where(AiRecommendation.merchant_id == m.id,
                                                                         AiRecommendation.status == "pending"))
    return {
        "merchant": merchant_out(m),
        "today": {"orders": n24, "sales": money(gross24)},
        "period_days": days,
        "period": {"orders": n30, "sales": money(gross30), "commission": money(comm30),
                   "net_revenue_recovered": money(gross30 - comm30), "cancellations": cancelled},
        "pending_collections": pending,
        "active_listings": len(active),
        "remaining_units": sum(l.quantity_available for l in active),
        "impact": impact_summary(db, merchant_id=m.id),
        "daily": [{"date": str(r[0]), "orders": r[1], "sales_kwd": fils_to_kwd(r[2] or 0)} for r in rows],
        "top_products": [{"title": t, "units": int(u)} for t, u in top],
        "recent_reviews": [{"rating": r.rating, "comment": r.comment, "at": iso(r.created_at)} for r in reviews],
        "pending_ai_recommendations": pending_ai,
    }


@router.get("/reports/orders.csv", dependencies=[Depends(require("orders.merchant"))])
def export_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["order_code", "status", "created_at_utc", "collected_at_utc", "items", "total_kwd", "commission_kwd",
                "net_kwd", "customer_savings_kwd"])
    for o in db.scalars(select(Order).where(Order.merchant_id == m.id).order_by(Order.id)):
        w.writerow([o.code, o.status, iso(o.created_at), iso(o.collected_at),
                    "; ".join(f"{i.quantity}x {i.title_en}" for i in o.items), fils_to_kwd(o.total_fils),
                    fils_to_kwd(o.commission_fils), fils_to_kwd(o.total_fils - o.commission_fils),
                    fils_to_kwd(o.savings_fils)])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f"attachment; filename=foodsave-orders-{m.id}.csv"})


# ------------------------------------------------------------------ AI tools (merchant-controlled)
@router.get("/ai/forecast", dependencies=[Depends(require("ai.merchant"))])
def ai_forecast(days: int = 7, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..ai_bridge import forecast_for_merchant
    m = merchant_for_user(db, user)
    return forecast_for_merchant(db, m, days)


@router.post("/ai/pricing/{listing_id}", dependencies=[Depends(require("ai.merchant"))])
def ai_pricing(listing_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..ai_bridge import pricing_for_listing
    m = merchant_for_user(db, user)
    l = db.get(SurplusListing, listing_id)
    if not l or l.merchant_id != m.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Listing not found"})
    rec = pricing_for_listing(l)
    r = AiRecommendation(merchant_id=m.id, listing_id=l.id, kind="pricing", payload=rec)
    db.add(r)
    db.commit()
    return {"recommendation_id": r.id, **rec, "requires_approval": True}


@router.post("/ai/recommendations/{rec_id}/{decision}", dependencies=[Depends(require("ai.merchant"))])
def decide_recommendation(rec_id: int, decision: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = merchant_for_user(db, user)
    r = db.get(AiRecommendation, rec_id)
    if not r or r.merchant_id != m.id or r.status != "pending" or decision not in ("approve", "reject"):
        raise HTTPException(404, detail={"code": "not_found", "message": "Recommendation not found"})
    r.status, r.decided_by, r.decided_at = ("approved" if decision == "approve" else "rejected"), user.id, utcnow()
    if decision == "approve" and r.kind == "pricing" and r.listing_id:
        l = db.get(SurplusListing, r.listing_id)
        new_price = int(r.payload["recommended_price_fils"])
        if l.status in ("active", "scheduled") and l.min_price_fils <= new_price <= l.original_price_fils:
            l.price_fils = new_price
            db.add(PriceHistory(listing_id=l.id, price_fils=new_price, changed_by=user.id, source="ai_approved"))
    db.commit()
    return {"status": r.status}


class WriterIn(BaseModel):
    product_name: str = Field(min_length=2, max_length=120)
    category: str | None = None
    notes: str = Field("", max_length=500)


@router.post("/ai/listing-writer", dependencies=[Depends(require("ai.merchant"))])
def listing_writer(body: WriterIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..ai_bridge import write_listing
    m = merchant_for_user(db, user)
    return write_listing(db, user, body.product_name, body.category, body.notes, m.name_en)
