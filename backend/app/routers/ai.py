from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..ai_bridge import assistant_chat
from ..db import get_db
from ..models import AiUsage, User
from ..security import current_user_optional, rate_limit
from ..utils import utcnow

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])
DAILY_LIMIT_USER = 60
DAILY_LIMIT_ANON = 15


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    lat: float | None = None
    lng: float | None = None


@router.post("/assistant", dependencies=[Depends(rate_limit("ai", 20, 60))])
def chat(body: ChatIn, request: Request, user: User | None = Depends(current_user_optional),
         db: Session = Depends(get_db)):
    """FoodSave AI: answers only from live inventory. Usage-capped per user per day (cost control)."""
    if user:
        used = db.scalar(select(func.count(AiUsage.id)).where(AiUsage.user_id == user.id,
                                                              AiUsage.created_at >= utcnow() - timedelta(days=1)))
        if used >= DAILY_LIMIT_USER:
            raise HTTPException(429, detail={"code": "ai_daily_limit", "message": "Daily assistant limit reached."})
    out = assistant_chat(db, user, body.message, body.lat, body.lng)
    return {"reply": out["reply"], "engine": out["engine"],
            "results": [{"id": r["id"], "title_en": r["title_en"], "title_ar": r["title_ar"],
                         "merchant_en": r["merchant"]["name_en"], "merchant_ar": r["merchant"]["name_ar"],
                         "price": r["price"], "discount_percent": r["discount_percent"], "image_url": r["image_url"],
                         "distance_km": r.get("distance_km")} for r in out["results"][:5]]}
