"""Authentication, authorization, rate limiting and audit helpers."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import timedelta

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import ApiToken, AuditLog, Merchant, MerchantStaff, User
from .utils import utcnow

ROLES = ("customer", "merchant", "merchant_staff", "charity", "delivery", "support", "admin", "super_admin")

# Role -> permissions. Seeded into roles/permissions tables for the admin UI as well.
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "customer": {"orders.own", "cart.own", "reviews.write", "favorites.own", "reports.write"},
    "merchant": {"merchant.manage", "listings.manage", "orders.merchant", "pickup.redeem", "staff.manage", "ai.merchant"},
    "merchant_staff": {"orders.merchant", "pickup.redeem", "listings.manage"},
    "charity": {"donations.request", "donations.collect"},
    "delivery": {"deliveries.own"},
    "support": {"support.manage", "orders.view_all", "refunds.create", "reports.manage"},
    "admin": {"admin.panel", "merchants.verify", "listings.moderate", "users.manage", "orders.view_all",
              "refunds.create", "reports.manage", "support.manage", "charities.verify", "settings.view"},
    "super_admin": {"*"},
}


def has_permission(user: User, perm: str) -> bool:
    perms = ROLE_PERMISSIONS.get(user.role, set())
    return "*" in perms or perm in perms


# ------------------------------------------------------------------ passwords (stdlib scrypt)
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        _, n, r, p, salt_hex, dk_hex = stored.split("$")
        dk = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:  # noqa: BLE001
        return False


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def hash_otp(phone: str, code: str) -> str:
    return hmac.new(settings.secret_key.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


# ------------------------------------------------------------------ tokens (Sanctum-style opaque)
def issue_token(db: Session, user: User, name: str = "mobile") -> str:
    raw = secrets.token_urlsafe(40)
    db.add(ApiToken(user_id=user.id, token_hash=sha256(raw), name=name,
                    expires_at=utcnow() + timedelta(days=settings.token_ttl_days)))
    return raw


def _bearer(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


def current_user_optional(request: Request, db: Session = Depends(get_db)) -> User | None:
    raw = _bearer(request)
    if not raw:
        return None
    tok = db.scalar(select(ApiToken).where(ApiToken.token_hash == sha256(raw)))
    if not tok or tok.expires_at < utcnow():
        return None
    user = db.get(User, tok.user_id)
    if not user or not user.is_active or user.deleted_at:
        return None
    tok.last_used_at = utcnow()
    db.commit()
    request.state.token_id = tok.id
    return user


def current_user(user: User | None = Depends(current_user_optional)) -> User:
    if not user:
        raise HTTPException(401, detail={"code": "unauthenticated", "message": "Authentication required"})
    return user


def require(*perms: str):
    def dep(user: User = Depends(current_user)) -> User:
        if not any(has_permission(user, p) for p in perms):
            raise HTTPException(403, detail={"code": "forbidden", "message": "You do not have permission for this action"})
        return user
    return dep


def merchant_for_user(db: Session, user: User) -> Merchant:
    """Resolve the merchant the user owns or works for."""
    m = db.scalar(select(Merchant).where(Merchant.owner_id == user.id))
    if m:
        return m
    staff = db.scalar(select(MerchantStaff).where(MerchantStaff.user_id == user.id))
    if staff:
        return db.get(Merchant, staff.merchant_id)
    raise HTTPException(404, detail={"code": "no_merchant", "message": "No merchant account linked to this user"})


# ------------------------------------------------------------------ rate limiting
class RateLimiter:
    """In-memory sliding-window limiter. For multi-instance production use Redis (see docs/SECURITY.md)."""

    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_s: int) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window_s:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def reset(self):
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def rate_limit(bucket: str, limit: int, window_s: int):
    def dep(request: Request):
        ip = request.client.host if request.client else "anon"
        if not limiter.hit(f"{bucket}:{ip}", limit, window_s):
            raise HTTPException(429, detail={"code": "rate_limited", "message": "Too many requests. Please try again later."})
    return dep


def audit(db: Session, actor: User | None, action: str, entity: str, entity_id: int | None = None,
          meta: dict | None = None, request: Request | None = None) -> None:
    db.add(AuditLog(actor_id=actor.id if actor else None, action=action, entity=entity, entity_id=entity_id,
                    meta=meta or {}, ip=(request.client.host if request and request.client else None)))
