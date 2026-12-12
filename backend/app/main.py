"""FoodSave Kuwait API — application entry point.

Run locally:  uvicorn app.main:app --reload   (from the backend/ folder)
Docs:         http://localhost:8000/docs  (Swagger)  ·  /openapi.json
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .config import PROJECT_DIR, settings
from .db import Base, engine
from .routers import admin, ai, auth, catalog, customer, donations, merchant, payments

logging.basicConfig(level=logging.INFO)
settings.validate()

app = FastAPI(
    title="FoodSave Kuwait API",
    version="1.0.0",
    description="Save Food. Save Money. Save the Planet. — Surplus-food rescue marketplace API for Kuwait. "
                "All money values are integer fils (1 KWD = 1000 fils) plus a formatted KWD string.",
)

app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
                   allow_methods=["*"], allow_headers=["*"], allow_credentials=False)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "geolocation=(self), camera=(self)")
    if settings.is_production:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return resp


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail or "Error")}
    return JSONResponse({"error": detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    fields = [{"field": ".".join(str(x) for x in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse({"error": {"code": "validation_failed", "message": "Some fields are invalid.",
                                   "fields": fields}}, status_code=422)


for r in (auth.router, catalog.router, customer.router, merchant.router, admin.router, donations.router,
          ai.router, payments.router):
    app.include_router(r)


@app.on_event("startup")
def _startup():
    Base.metadata.create_all(engine)  # idempotent; production should run migrations (see docs/DATABASE.md)
    import os
    if not settings.is_production and os.getenv("DEMO_AUTO_REFRESH", "true").lower() == "true":
        from sqlalchemy import func, select
        from .db import SessionLocal
        from .models import SurplusListing
        from .seed import refresh_demo_listings
        with SessionLocal() as db:
            demo = db.scalar(select(func.count(SurplusListing.id)).where(SurplusListing.is_demo.is_(True)))
            live = db.scalar(select(func.count(SurplusListing.id)).where(SurplusListing.is_demo.is_(True),
                                                                          SurplusListing.status == "active"))
            if demo and live < demo // 2:
                logging.getLogger("foodsave").info("Refreshed %s demo listings", refresh_demo_listings(db))


@app.get("/health", tags=["ops"])
def health():
    from sqlalchemy import text
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    return {"status": "ok", "env": settings.app_env, "payment_gateway": settings.payment_gateway,
            "ai": "remote" if settings.ai_service_url else "in-process",
            "openai": bool(settings.openai_api_key), "gemini": bool(settings.gemini_api_key), "otp_dev_mode": settings.otp_dev_mode and not settings.is_production}


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/app/")


for mount, folder in (("/app", "web-app"), ("/merchant", "merchant-portal"), ("/admin", "admin-dashboard"),
                      ("/assets", "assets")):
    path = PROJECT_DIR / folder
    if path.exists():
        app.mount(mount, StaticFiles(directory=str(path), html=True), name=folder)
