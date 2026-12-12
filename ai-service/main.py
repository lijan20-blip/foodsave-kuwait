"""FoodSave Kuwait AI service (FastAPI). Internal-only: every call requires the shared AI_INTERNAL_TOKEN.

Run:  uvicorn main:app --port 8001
"""
from __future__ import annotations

import hmac
import os

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from foodsave_ai.assistant import parse_query
from foodsave_ai.forecasting import forecast_surplus, unsold_insights
from foodsave_ai.listing_writer import write_gemini, write_openai, write_rules
from foodsave_ai.pricing import recommend_price
from foodsave_ai.recommend import rank

TOKEN = os.getenv("AI_INTERNAL_TOKEN", "dev-internal-token")
OPENAI_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.7-flash")

app = FastAPI(title="FoodSave Kuwait AI Service", version="1.0.0")


def auth(authorization: str = Header("")):
    if not hmac.compare_digest(authorization, f"Bearer {TOKEN}"):
        raise HTTPException(401, "invalid internal token")


@app.get("/health")
def health():
    return {"status": "ok", "openai_configured": bool(OPENAI_KEY), "gemini_configured": bool(GEMINI_KEY)}


class ForecastIn(BaseModel):
    history: list[dict]
    horizon_days: int = Field(7, ge=1, le=30)


@app.post("/v1/forecast", dependencies=[Depends(auth)])
def forecast(body: ForecastIn):
    out = forecast_surplus(body.history, body.horizon_days)
    out["insights"] = unsold_insights(body.history)
    return out


class PricingIn(BaseModel):
    original_fils: int
    current_fils: int
    min_fils: int = 0
    hours_left: float
    quantity_total: int
    quantity_available: int
    category: str = "meals"
    hours_listed: float = 1.0


@app.post("/v1/pricing", dependencies=[Depends(auth)])
def pricing(body: PricingIn):
    return recommend_price(**body.model_dump())


class RecommendIn(BaseModel):
    user: dict
    items: list[dict]
    limit: int = 10


@app.post("/v1/recommend", dependencies=[Depends(auth)])
def recommend(body: RecommendIn):
    return {"results": rank(body.user, body.items, body.limit)}


class ParseIn(BaseModel):
    message: str = Field(max_length=500)
    areas: list[dict] = []


@app.post("/v1/assistant/parse", dependencies=[Depends(auth)])
def parse(body: ParseIn):
    return parse_query(body.message, body.areas)


class WriterIn(BaseModel):
    product_name: str
    category: str | None = None
    notes: str = ""
    merchant: str = ""


@app.post("/v1/listing-writer", dependencies=[Depends(auth)])
def writer(body: WriterIn):
    if GEMINI_KEY:
        try:
            return write_gemini(body.product_name, body.category, body.notes, body.merchant, api_key=GEMINI_KEY,
                                model=GEMINI_MODEL)
        except Exception:  # noqa: BLE001 — fall back
            pass
    if OPENAI_KEY:
        try:
            return write_openai(body.product_name, body.category, body.notes, body.merchant, api_key=OPENAI_KEY,
                                model=OPENAI_MODEL)
        except Exception:  # noqa: BLE001 — fall back to rules
            pass
    return write_rules(body.product_name, body.category, body.notes, body.merchant)
