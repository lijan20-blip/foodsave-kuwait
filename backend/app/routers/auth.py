from __future__ import annotations

import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import ApiToken, Merchant, OtpVerification, Referral, User, UserProfile
from ..security import (
    audit, current_user, hash_otp, hash_password, issue_token, rate_limit, sha256, verify_password,
)
from ..services.engagement import prefs_for, rewards_summary
from ..utils import iso, normalize_kw_phone, utcnow

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_reset_tokens: dict[str, tuple[int, object]] = {}  # dev-only in-memory store; production uses mail + DB table


class OtpRequest(BaseModel):
    phone: str
    purpose: str = Field("login", pattern="^(login|register|verify)$")


class OtpVerify(BaseModel):
    phone: str
    code: str = Field(min_length=6, max_length=6)
    name: str | None = Field(None, max_length=120)
    referral_code: str | None = None
    privacy_consent: bool = True


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = None
    locale: str = Field("en", pattern="^(en|ar)$")
    privacy_consent: bool


class LoginIn(BaseModel):
    login: str  # email or +965 phone
    password: str


class ProfileIn(BaseModel):
    name: str | None = Field(None, max_length=120)
    locale: str | None = Field(None, pattern="^(en|ar)$")
    dietary: list[str] | None = None
    favorite_categories: list[str] | None = None
    budget_fils: int | None = Field(None, ge=0)
    lat: float | None = Field(None, ge=28.4, le=30.2)
    lng: float | None = Field(None, ge=46.5, le=48.6)
    personalization_consent: bool | None = None


def user_out(db: Session, u: User) -> dict:
    p = u.profile
    merchant = db.scalar(select(Merchant).where(Merchant.owner_id == u.id))
    return {
        "id": u.id, "name": u.name, "email": u.email, "phone": u.phone, "role": u.role, "locale": u.locale,
        "phone_verified": bool(u.phone_verified_at), "email_verified": bool(u.email_verified_at),
        "referral_code": u.referral_code, "is_demo": u.is_demo, "created_at": iso(u.created_at),
        "profile": {"dietary": p.dietary if p else [], "favorite_categories": p.favorite_categories if p else [],
                    "budget_fils": p.budget_fils if p else None, "lat": p.lat if p else None,
                    "lng": p.lng if p else None,
                    "personalization_consent": p.personalization_consent if p else True},
        "merchant": ({"id": merchant.id, "status": merchant.status, "name_en": merchant.name_en} if merchant else None),
    }


def _ensure_profile(db: Session, u: User):
    if not u.profile:
        db.add(UserProfile(user_id=u.id, dietary=[], favorite_categories=[]))
        db.flush()
        db.refresh(u)
    prefs_for(db, u.id)
    if not u.referral_code:
        u.referral_code = secrets.token_hex(3).upper() + str(u.id)


@router.post("/otp/request", dependencies=[Depends(rate_limit("otp", 10, 3600))])
def request_otp(body: OtpRequest, request: Request, db: Session = Depends(get_db)):
    phone = normalize_kw_phone(body.phone)
    if not phone:
        raise HTTPException(422, detail={"code": "invalid_phone", "message": "Enter a valid Kuwait mobile number (+965 XXXXXXXX)."})
    now = utcnow()
    last = db.scalar(select(OtpVerification).where(OtpVerification.phone == phone)
                     .order_by(OtpVerification.id.desc()))
    if last and (now - last.created_at).total_seconds() < settings.otp_resend_cooldown_seconds:
        wait = settings.otp_resend_cooldown_seconds - int((now - last.created_at).total_seconds())
        raise HTTPException(429, detail={"code": "otp_cooldown", "message": f"Please wait {wait}s before requesting a new code.",
                                         "retry_after": wait})
    hour_count = db.scalar(select(func.count(OtpVerification.id)).where(
        OtpVerification.phone == phone, OtpVerification.created_at >= now - timedelta(hours=1)))
    if hour_count >= settings.otp_max_per_hour:
        raise HTTPException(429, detail={"code": "otp_hourly_limit", "message": "Too many codes requested. Try again in an hour."})
    code = f"{secrets.randbelow(10**6):06d}"
    db.add(OtpVerification(phone=phone, code_hash=hash_otp(phone, code), purpose=body.purpose,
                           expires_at=now + timedelta(seconds=settings.otp_ttl_seconds),
                           ip=request.client.host if request.client else None))
    db.commit()
    resp = {"phone": phone, "expires_in": settings.otp_ttl_seconds, "resend_after": settings.otp_resend_cooldown_seconds}
    if settings.otp_dev_mode and not settings.is_production:
        resp["dev_code"] = code  # DEVELOPMENT ONLY — never returned in production (enforced in Settings.validate)
    # else: dispatch via SMS provider (see docs/INTEGRATIONS.md)
    return resp


@router.post("/otp/verify", dependencies=[Depends(rate_limit("otp_verify", 20, 900))])
def verify_otp(body: OtpVerify, request: Request, db: Session = Depends(get_db)):
    phone = normalize_kw_phone(body.phone)
    if not phone:
        raise HTTPException(422, detail={"code": "invalid_phone", "message": "Invalid phone number"})
    otp = db.scalar(select(OtpVerification).where(OtpVerification.phone == phone, OtpVerification.consumed_at.is_(None))
                    .order_by(OtpVerification.id.desc()))
    now = utcnow()
    if not otp or otp.expires_at < now:
        raise HTTPException(400, detail={"code": "otp_expired", "message": "Code expired. Request a new one."})
    if otp.attempts >= settings.otp_max_attempts:
        raise HTTPException(429, detail={"code": "otp_locked", "message": "Too many wrong attempts. Request a new code."})
    if not secrets.compare_digest(otp.code_hash, hash_otp(phone, body.code)):
        otp.attempts += 1
        db.commit()
        raise HTTPException(400, detail={"code": "otp_invalid", "message": "Incorrect code.",
                                         "attempts_left": settings.otp_max_attempts - otp.attempts})
    otp.consumed_at = now
    user = db.scalar(select(User).where(User.phone == phone))
    is_new = user is None
    if is_new:
        user = User(phone=phone, name=body.name or "", role="customer", phone_verified_at=now,
                    privacy_consent_at=now if body.privacy_consent else None)
        db.add(user)
        db.flush()
        if body.referral_code:
            ref = db.scalar(select(User).where(User.referral_code == body.referral_code.upper()))
            if ref and ref.id != user.id:
                db.add(Referral(referrer_id=ref.id, referee_id=user.id))
    else:
        if not user.is_active or user.deleted_at:
            raise HTTPException(403, detail={"code": "account_disabled", "message": "This account is disabled."})
        user.phone_verified_at = user.phone_verified_at or now
    _ensure_profile(db, user)
    token = issue_token(db, user)
    audit(db, user, "auth.otp_login", "user", user.id, {"new": is_new}, request)
    db.commit()
    db.refresh(user)
    return {"token": token, "is_new_user": is_new, "user": user_out(db, user)}


@router.post("/register", dependencies=[Depends(rate_limit("register", 10, 3600))])
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if not body.privacy_consent:
        raise HTTPException(422, detail={"code": "consent_required", "message": "Privacy consent is required."})
    phone = None
    if body.phone:
        phone = normalize_kw_phone(body.phone)
        if not phone:
            raise HTTPException(422, detail={"code": "invalid_phone", "message": "Invalid Kuwait mobile number."})
        if db.scalar(select(User).where(User.phone == phone)):
            raise HTTPException(409, detail={"code": "phone_taken", "message": "Phone already registered."})
    if db.scalar(select(User).where(func.lower(User.email) == body.email.lower())):
        raise HTTPException(409, detail={"code": "email_taken", "message": "Email already registered."})
    u = User(name=body.name, email=body.email.lower(), phone=phone, password_hash=hash_password(body.password),
             locale=body.locale, privacy_consent_at=utcnow())
    db.add(u)
    db.flush()
    _ensure_profile(db, u)
    token = issue_token(db, u)
    audit(db, u, "auth.register", "user", u.id, {}, request)
    db.commit()
    db.refresh(u)
    resp = {"token": token, "user": user_out(db, u)}
    if not settings.is_production:
        resp["dev_email_verification_token"] = sha256(f"verify:{u.id}:{settings.secret_key}")[:24]
    return resp


@router.post("/email/verify")
def verify_email(token: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if token != sha256(f"verify:{user.id}:{settings.secret_key}")[:24]:
        raise HTTPException(400, detail={"code": "invalid_token", "message": "Invalid verification token."})
    user.email_verified_at = utcnow()
    db.commit()
    return {"email_verified": True}


@router.post("/login", dependencies=[Depends(rate_limit("login", 10, 300))])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ident = body.login.strip()
    phone = normalize_kw_phone(ident)
    q = select(User).where(User.phone == phone) if phone else select(User).where(func.lower(User.email) == ident.lower())
    u = db.scalar(q)
    if not u or not verify_password(body.password, u.password_hash):
        audit(db, None, "auth.login_failed", "user", u.id if u else None, {"login": ident[:3] + "***"}, request)
        db.commit()
        raise HTTPException(401, detail={"code": "invalid_credentials", "message": "Incorrect login or password."})
    if not u.is_active or u.deleted_at:
        raise HTTPException(403, detail={"code": "account_disabled", "message": "This account is disabled."})
    _ensure_profile(db, u)
    token = issue_token(db, u, "web" if u.role in ("admin", "super_admin", "support") else "mobile")
    audit(db, u, "auth.login", "user", u.id, {}, request)
    db.commit()
    db.refresh(u)
    return {"token": token, "user": user_out(db, u)}


@router.post("/social")
def social_login(provider: str):
    """Google / Apple Sign-In. Requires provider credentials; verify the ID token server-side."""
    raise HTTPException(501, detail={"code": "not_configured",
                                     "message": f"{provider} sign-in requires OAuth credentials. See docs/INTEGRATIONS.md."})


@router.post("/password/forgot", dependencies=[Depends(rate_limit("forgot", 5, 3600))])
def forgot_password(email: EmailStr, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    resp = {"message": "If the email exists, a reset link has been sent."}
    if u:
        tok = secrets.token_urlsafe(24)
        _reset_tokens[sha256(tok)] = (u.id, utcnow() + timedelta(minutes=30))
        if not settings.is_production:
            resp["dev_reset_token"] = tok
    return resp


class ResetIn(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=128)


@router.post("/password/reset")
def reset_password(body: ResetIn, db: Session = Depends(get_db)):
    entry = _reset_tokens.pop(sha256(body.token), None)
    if not entry or entry[1] < utcnow():
        raise HTTPException(400, detail={"code": "invalid_token", "message": "Reset link is invalid or expired."})
    u = db.get(User, entry[0])
    u.password_hash = hash_password(body.password)
    db.execute(delete(ApiToken).where(ApiToken.user_id == u.id))  # revoke all sessions
    db.commit()
    return {"message": "Password updated. Please sign in again."}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    out = user_out(db, user)
    out["rewards"] = rewards_summary(db, user)
    return out


@router.patch("/me")
def update_me(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _ensure_profile(db, user)
    data = body.model_dump(exclude_none=True)
    if "name" in data:
        user.name = data.pop("name")
    if "locale" in data:
        user.locale = data.pop("locale")
    for k, v in data.items():
        setattr(user.profile, k, v)
    db.commit()
    db.refresh(user)
    return user_out(db, user)


@router.post("/logout")
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    tid = getattr(request.state, "token_id", None)
    if tid:
        db.execute(delete(ApiToken).where(ApiToken.id == tid))
        db.commit()
    return {"message": "Signed out"}


@router.delete("/me")
def delete_account(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Account deletion: personal data is anonymised; order records are retained for legal/accounting needs."""
    user.name = "Deleted user"
    user.email = None
    user.phone = None
    user.password_hash = None
    user.is_active = False
    user.deleted_at = utcnow()
    if user.profile:
        user.profile.lat = user.profile.lng = None
    db.execute(delete(ApiToken).where(ApiToken.user_id == user.id))
    audit(db, user, "auth.account_deleted", "user", user.id, {}, request)
    db.commit()
    return {"message": "Account deleted"}
