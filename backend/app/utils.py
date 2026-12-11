"""Small shared helpers: money, time, geo, phone validation."""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

KUWAIT_TZ = ZoneInfo("Asia/Kuwait")
KW_MOBILE_RE = re.compile(r"^\+965[4569]\d{7}$")


def utcnow() -> datetime:
    """Naive UTC timestamp (stored consistently across SQLite/Postgres)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_kuwait(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc).astimezone(KUWAIT_TZ).isoformat()


def iso(dt: datetime | None) -> str | None:
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z") if dt else None


def parse_dt(value: str) -> datetime:
    """Parse ISO8601 (with or without offset) into naive UTC."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KUWAIT_TZ)  # assume local Kuwait time when no offset given
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def normalize_kw_phone(raw: str) -> str | None:
    digits = re.sub(r"[^\d+]", "", raw or "")
    if digits.startswith("00965"):
        digits = "+965" + digits[5:]
    elif digits.startswith("965") and len(digits) == 11:
        digits = "+" + digits
    elif len(digits) == 8 and digits[0] in "4569":
        digits = "+965" + digits
    return digits if KW_MOBILE_RE.match(digits) else None


# ---- Money (integer fils; 1 KWD = 1000 fils) ----
def fils_to_kwd(fils: int) -> str:
    sign = "-" if fils < 0 else ""
    fils = abs(int(fils))
    return f"{sign}{fils // 1000}.{fils % 1000:03d}"


def kwd_to_fils(value) -> int:
    from decimal import Decimal, ROUND_HALF_UP

    d = Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return int(d * 1000)


def money(fils: int) -> dict:
    return {"fils": int(fils), "kwd": fils_to_kwd(fils), "display": f"KWD {fils_to_kwd(fils)}"}


def discount_pct(original: int, price: int) -> int:
    if original <= 0:
        return 0
    return round((original - price) * 100 / original)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))
