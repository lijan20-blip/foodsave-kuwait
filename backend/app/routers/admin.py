"""Super-admin / admin / support API used by the admin dashboard."""
from __future__ import annotations

import csv
import io
from datetime import timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (
    ApplicationSetting, AuditLog, Charity, DirectoryRecord, FoodSafetyReport, Governorate, Merchant, MerchantBranch,
    MerchantDocument, Order, OrderItem, Payment, ProductRecall, PushLog, Refund, Settlement, SupportTicket,
    SurplusListing, SustainabilityMetric, User,
)
from ..security import audit, current_user, require
from ..serializers import listing_out, merchant_out, order_out
from ..services import orders as order_svc
from ..services.engagement import impact_summary, notify
from ..utils import fils_to_kwd, iso, money, parse_dt, utcnow

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/dashboard", dependencies=[Depends(require("admin.panel", "support.manage"))])
def dashboard(db: Session = Depends(get_db)):
    now = utcnow()
    since = now - timedelta(days=30)
    count = lambda m, *w: db.scalar(select(func.count(m.id)).where(*w))  # noqa: E731
    gmv = db.scalar(select(func.coalesce(func.sum(Order.total_fils), 0)).where(Order.status == "collected"))
    comm = db.scalar(select(func.coalesce(func.sum(Order.commission_fils), 0)).where(Order.status == "collected"))
    gov = db.execute(select(Governorate.name_en, func.count(Order.id), func.coalesce(func.sum(Order.total_fils), 0))
                     .join(MerchantBranch, MerchantBranch.governorate_id == Governorate.id)
                     .join(Order, Order.branch_id == MerchantBranch.id)
                     .where(Order.status == "collected").group_by(Governorate.id)).all()
    daily = db.execute(select(func.date(Order.created_at), func.count(Order.id))
                       .where(Order.created_at >= since).group_by(func.date(Order.created_at))
                       .order_by(func.date(Order.created_at))).all()
    return {
        "users": {"customers": count(User, User.role == "customer"), "total": count(User)},
        "merchants": {"approved": count(Merchant, Merchant.status == "approved"),
                      "pending": count(Merchant, Merchant.status == "pending"),
                      "suspended": count(Merchant, Merchant.status == "suspended")},
        "listings": {"active": count(SurplusListing, SurplusListing.status == "active"),
                     "suspended": count(SurplusListing, SurplusListing.status == "suspended")},
        "orders": {"total": count(Order), "collected": count(Order, Order.status == "collected"),
                   "pending_collection": count(Order, Order.status.in_(("paid", "confirmed", "ready"))),
                   "refunded": count(Order, Order.status == "refunded")},
        "gmv": money(gmv), "commission": money(comm),
        "open_safety_reports": count(FoodSafetyReport, FoodSafetyReport.status != "resolved"),
        "open_tickets": count(SupportTicket, SupportTicket.status == "open"),
        "pending_charities": count(Charity, Charity.status == "pending"),
        "impact": impact_summary(db),
        "by_governorate": [{"name": g, "orders": n, "gmv_kwd": fils_to_kwd(v)} for g, n, v in gov],
        "daily_orders": [{"date": str(d), "orders": n} for d, n in daily],
    }


# ------------------------------------------------------------------ merchants
@router.get("/merchants", dependencies=[Depends(require("merchants.verify"))])
def merchants(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Merchant).order_by(Merchant.id.desc())
    if status:
        q = q.where(Merchant.status == status)
    out = []
    for m in db.scalars(q.limit(500)):
        d = merchant_out(m, full=True)
        d["documents"] = [{"id": x.id, "doc_type": x.doc_type, "status": x.status, "name": x.original_name}
                          for x in db.scalars(select(MerchantDocument).where(MerchantDocument.merchant_id == m.id))]
        out.append(d)
    return {"data": out}


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject|suspend|reinstate)$")
    reason: str | None = Field(None, max_length=500)


@router.post("/merchants/{merchant_id}/decision", dependencies=[Depends(require("merchants.verify"))])
def merchant_decision(merchant_id: int, body: DecisionIn, request: Request, user: User = Depends(current_user),
                      db: Session = Depends(get_db)):
    m = db.get(Merchant, merchant_id)
    if not m:
        raise HTTPException(404)
    if body.decision in ("reject", "suspend") and not body.reason:
        raise HTTPException(422, detail={"code": "reason_required", "message": "A reason is required"})
    if body.decision == "approve":
        m.status, m.verified_at, m.verified_by, m.rejection_reason = "approved", utcnow(), user.id, None
        for d in db.scalars(select(MerchantDocument).where(MerchantDocument.merchant_id == m.id)):
            d.status = "approved"
        notify(db, m.owner_id, "merchant_approved", ("You're verified!", "تم التحقق من حسابك!"),
               ("Your business can now publish rescue offers.", "يمكنك الآن نشر عروض الإنقاذ."))
    elif body.decision == "reject":
        m.status, m.rejection_reason = "rejected", body.reason
        notify(db, m.owner_id, "merchant_rejected", ("Verification update", "تحديث التحقق"),
               (f"Application not approved: {body.reason}", f"لم تتم الموافقة: {body.reason}"))
    elif body.decision == "suspend":
        m.status, m.rejection_reason = "suspended", body.reason
        for l in db.scalars(select(SurplusListing).where(SurplusListing.merchant_id == m.id,
                                                         SurplusListing.status == "active")):
            l.status, l.status_reason = "suspended", f"merchant suspended: {body.reason}"
    elif body.decision == "reinstate":
        m.status = "approved"
    audit(db, user, f"merchant.{body.decision}", "merchant", m.id, {"reason": body.reason}, request)
    db.commit()
    return merchant_out(m, full=True)


# ------------------------------------------------------------------ listings moderation & food safety
@router.get("/listings", dependencies=[Depends(require("listings.moderate"))])
def listings(status: str | None = None, db: Session = Depends(get_db)):
    q = select(SurplusListing).order_by(SurplusListing.id.desc())
    if status:
        q = q.where(SurplusListing.status == status)
    return {"data": [listing_out(l) for l in db.scalars(q.limit(300))]}


@router.post("/listings/{listing_id}/suspend", dependencies=[Depends(require("listings.moderate"))])
def suspend_listing(listing_id: int, body: DecisionIn, request: Request, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    l = db.get(SurplusListing, listing_id)
    if not l:
        raise HTTPException(404)
    l.status, l.status_reason = ("suspended", body.reason or "food safety review") if body.decision == "suspend" else (
        ("active" if l.quantity_available > 0 and l.pickup_end > utcnow() else "expired"), None)
    audit(db, user, f"listing.{body.decision}", "listing", l.id, {"reason": body.reason}, request)
    db.commit()
    return listing_out(l)


@router.get("/food-safety-reports", dependencies=[Depends(require("reports.manage"))])
def safety_reports(db: Session = Depends(get_db)):
    out = []
    for r in db.scalars(select(FoodSafetyReport).order_by(FoodSafetyReport.id.desc()).limit(200)):
        l = db.get(SurplusListing, r.listing_id)
        out.append({"id": r.id, "reason": r.reason, "details": r.details, "status": r.status,
                    "resolution": r.resolution, "created_at": iso(r.created_at),
                    "listing": {"id": l.id, "title_en": l.title_en, "merchant": l.merchant.name_en, "status": l.status}})
    return {"data": out}


class ResolveIn(BaseModel):
    status: str = Field(pattern="^(investigating|resolved)$")
    resolution: str | None = None
    suspend_listing: bool = False


@router.post("/food-safety-reports/{report_id}", dependencies=[Depends(require("reports.manage"))])
def resolve_report(report_id: int, body: ResolveIn, request: Request, user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    r = db.get(FoodSafetyReport, report_id)
    if not r:
        raise HTTPException(404)
    r.status, r.resolution = body.status, body.resolution
    if body.suspend_listing:
        l = db.get(SurplusListing, r.listing_id)
        l.status, l.status_reason = "suspended", f"safety report #{r.id}"
    audit(db, user, "safety_report.update", "food_safety_report", r.id, body.model_dump(), request)
    db.commit()
    return {"id": r.id, "status": r.status}


class RecallIn(BaseModel):
    listing_id: int
    reason: str = Field(min_length=5, max_length=1000)


@router.post("/recalls", dependencies=[Depends(require("listings.moderate"))])
def recall(body: RecallIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Suspend the listing and notify every customer who bought it (traceability via order_items)."""
    l = db.get(SurplusListing, body.listing_id)
    if not l:
        raise HTTPException(404)
    l.status, l.status_reason = "suspended", "product recall"
    orders = db.scalars(select(Order).join(OrderItem, OrderItem.order_id == Order.id)
                        .where(OrderItem.listing_id == l.id, Order.status.notin_(("cancelled", "expired")))).unique().all()
    for o in orders:
        notify(db, o.user_id, "recall", ("Important food safety notice", "تنبيه هام بشأن سلامة الغذاء"),
               (f"'{l.title_en}' from order {o.code} has been recalled: {body.reason}. Do not consume it.",
                f"تم سحب '{l.title_ar}' من الطلب {o.code}: {body.reason}. لا تستهلكه."), {"order_id": o.id})
    rc = ProductRecall(merchant_id=l.merchant_id, listing_id=l.id, reason=body.reason, affected_orders=len(orders),
                       created_by=user.id)
    db.add(rc)
    audit(db, user, "recall.created", "listing", l.id, {"orders": len(orders)}, request)
    db.commit()
    return {"recall_id": rc.id, "affected_orders": len(orders)}


# ------------------------------------------------------------------ users, orders, refunds
@router.get("/users", dependencies=[Depends(require("users.manage"))])
def users(role: str | None = None, q: str | None = None, db: Session = Depends(get_db)):
    s = select(User).order_by(User.id.desc())
    if role:
        s = s.where(User.role == role)
    if q:
        s = s.where((User.name.ilike(f"%{q}%")) | (User.email.ilike(f"%{q}%")) | (User.phone.ilike(f"%{q}%")))
    return {"data": [{"id": u.id, "name": u.name, "email": u.email, "phone": u.phone, "role": u.role,
                      "is_active": u.is_active, "created_at": iso(u.created_at)} for u in db.scalars(s.limit(300))]}


class UserPatch(BaseModel):
    is_active: bool | None = None
    role: str | None = None


@router.patch("/users/{user_id}", dependencies=[Depends(require("users.manage"))])
def patch_user(user_id: int, body: UserPatch, request: Request, user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404)
    if body.role:
        if user.role != "super_admin":
            raise HTTPException(403, detail={"code": "forbidden", "message": "Only super admins can change roles"})
        u.role = body.role
    if body.is_active is not None:
        if u.id == user.id:
            raise HTTPException(422, detail={"code": "self", "message": "You cannot deactivate yourself"})
        u.is_active = body.is_active
    audit(db, user, "user.updated", "user", u.id, body.model_dump(exclude_none=True), request)
    db.commit()
    return {"id": u.id, "role": u.role, "is_active": u.is_active}


@router.get("/orders", dependencies=[Depends(require("orders.view_all"))])
def orders(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Order).order_by(Order.id.desc())
    if status:
        q = q.where(Order.status == status)
    return {"data": [order_out(o, include_pickup=False) for o in db.scalars(q.limit(300))]}


class RefundIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


@router.post("/orders/{order_id}/refund", dependencies=[Depends(require("refunds.create"))])
def refund(order_id: int, body: RefundIn, request: Request, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(404)
    o = order_svc.cancel_order(db, o, user, body.reason, by_admin=True)
    audit(db, user, "order.refunded", "order", o.id, {"reason": body.reason}, request)
    db.commit()
    return order_out(o, include_pickup=False)


@router.get("/payments", dependencies=[Depends(require("orders.view_all"))])
def payments(db: Session = Depends(get_db)):
    return {"data": [{"id": p.id, "order_id": p.order_id, "provider": p.provider, "ref": p.provider_ref,
                      "method": p.method, "amount": money(p.amount_fils), "status": p.status,
                      "created_at": iso(p.created_at)}
                     for p in db.scalars(select(Payment).order_by(Payment.id.desc()).limit(300))],
            "refunds": [{"id": r.id, "order_id": r.order_id, "amount": money(r.amount_fils), "reason": r.reason,
                         "created_at": iso(r.created_at)}
                        for r in db.scalars(select(Refund).order_by(Refund.id.desc()).limit(100))]}


class SettlementIn(BaseModel):
    period_start: str
    period_end: str


@router.post("/settlements/generate", dependencies=[Depends(require("admin.panel"))])
def generate_settlements(body: SettlementIn, request: Request, user: User = Depends(current_user),
                         db: Session = Depends(get_db)):
    ps, pe = parse_dt(body.period_start), parse_dt(body.period_end)
    rows = db.execute(select(Order.merchant_id, func.count(Order.id), func.sum(Order.total_fils),
                             func.sum(Order.commission_fils))
                      .where(Order.status == "collected", Order.collected_at >= ps, Order.collected_at < pe)
                      .group_by(Order.merchant_id)).all()
    out = []
    for mid, n, gross, comm in rows:
        s = Settlement(merchant_id=mid, period_start=ps, period_end=pe, orders_count=n, gross_fils=gross,
                       commission_fils=comm, net_fils=gross - comm)
        db.add(s)
        out.append({"merchant_id": mid, "orders": n, "gross": money(gross), "commission": money(comm),
                    "net": money(gross - comm)})
    audit(db, user, "settlements.generated", "settlement", None, {"count": len(out)}, request)
    db.commit()
    return {"data": out}


# ------------------------------------------------------------------ charities, tickets, ops
@router.get("/charities", dependencies=[Depends(require("charities.verify"))])
def charities(db: Session = Depends(get_db)):
    return {"data": [{"id": c.id, "name_en": c.name_en, "name_ar": c.name_ar, "license_number": c.license_number,
                      "status": c.status} for c in db.scalars(select(Charity).order_by(Charity.id.desc()))]}


@router.post("/charities/{charity_id}/decision", dependencies=[Depends(require("charities.verify"))])
def charity_decision(charity_id: int, body: DecisionIn, request: Request, user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    c = db.get(Charity, charity_id)
    if not c:
        raise HTTPException(404)
    c.status = {"approve": "approved", "reject": "rejected", "suspend": "suspended", "reinstate": "approved"}[body.decision]
    audit(db, user, f"charity.{body.decision}", "charity", c.id, {"reason": body.reason}, request)
    db.commit()
    return {"id": c.id, "status": c.status}


@router.get("/support-tickets", dependencies=[Depends(require("support.manage"))])
def tickets(db: Session = Depends(get_db)):
    return {"data": [{"id": t.id, "user_id": t.user_id, "order_id": t.order_id, "kind": t.kind, "subject": t.subject,
                      "body": t.body, "status": t.status, "created_at": iso(t.created_at)}
                     for t in db.scalars(select(SupportTicket).order_by(SupportTicket.id.desc()).limit(200))]}


@router.get("/audit-logs", dependencies=[Depends(require("admin.panel"))])
def audit_logs(db: Session = Depends(get_db)):
    return {"data": [{"id": a.id, "actor_id": a.actor_id, "action": a.action, "entity": a.entity,
                      "entity_id": a.entity_id, "meta": a.meta, "ip": a.ip, "at": iso(a.created_at)}
                     for a in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(300))]}


@router.get("/push-logs", dependencies=[Depends(require("admin.panel"))])
def push_logs(db: Session = Depends(get_db)):
    return {"data": [{"id": p.id, "user_id": p.user_id, "status": p.status, "payload": p.payload,
                      "at": iso(p.created_at)} for p in db.scalars(select(PushLog).order_by(PushLog.id.desc()).limit(200))]}


@router.get("/settings", dependencies=[Depends(require("settings.view"))])
def get_settings(db: Session = Depends(get_db)):
    return {s.key: s.value for s in db.scalars(select(ApplicationSetting))}


@router.put("/settings/{key}", dependencies=[Depends(require("*"))])
def put_setting(key: str, value: dict, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(ApplicationSetting, key) or ApplicationSetting(key=key, value={})
    s.value = value
    db.merge(s)
    audit(db, user, "setting.updated", "application_setting", None, {"key": key}, request)
    db.commit()
    return {key: value}


@router.post("/jobs/run", dependencies=[Depends(require("admin.panel"))])
def run_jobs(db: Session = Depends(get_db)):
    from ..jobs import run_all
    return run_all(db)


@router.post("/directory/import", dependencies=[Depends(require("admin.panel"))])
async def directory_import(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """CSV columns: name,category,governorate,area,source. Duplicates (same name+area) are skipped.
    Imported records stay 'unclaimed' and can never publish offers until a verified merchant claims them."""
    raw = (await file.read(2 * 1024 * 1024)).decode("utf-8-sig")
    created = skipped = 0
    seen: set[tuple[str, str | None]] = set()
    for row in csv.DictReader(io.StringIO(raw)):
        name = (row.get("name") or "").strip()
        key = (name.lower(), row.get("area") or None)
        if not name or key in seen:
            skipped += 1
            continue
        seen.add(key)
        dup = db.scalar(select(DirectoryRecord).where(func.lower(DirectoryRecord.name) == name.lower(),
                                                      DirectoryRecord.area == (row.get("area") or None)))
        if dup:
            skipped += 1
            continue
        db.add(DirectoryRecord(name=name, category=(row.get("category") or "restaurant").strip(),
                               governorate=row.get("governorate"), area=row.get("area") or None,
                               source=row.get("source") or "csv_import"))
        created += 1
    db.commit()
    return {"created": created, "skipped_duplicates_or_invalid": skipped}


@router.get("/directory", dependencies=[Depends(require("admin.panel"))])
def directory(db: Session = Depends(get_db)):
    return {"data": [{"id": d.id, "name": d.name, "category": d.category, "governorate": d.governorate,
                      "area": d.area, "status": d.status, "source": d.source}
                     for d in db.scalars(select(DirectoryRecord).order_by(DirectoryRecord.name).limit(500))]}


@router.get("/export/impact.csv", dependencies=[Depends(require("admin.panel"))])
def export_impact(db: Session = Depends(get_db)):
    from fastapi.responses import StreamingResponse
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "order_id", "donation_id", "merchant_id", "governorate_id", "meals", "weight_kg", "co2e_kg_est",
                "customer_savings_kwd", "merchant_revenue_kwd", "recorded_at_utc"])
    for m in db.scalars(select(SustainabilityMetric).order_by(SustainabilityMetric.id)):
        w.writerow([m.id, m.order_id, m.donation_id, m.merchant_id, m.governorate_id, m.meals, m.weight_kg, m.co2e_kg,
                    fils_to_kwd(m.money_saved_fils), fils_to_kwd(m.revenue_recovered_fils), iso(m.recorded_at)])
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=foodsave-impact.csv"})
