"""Payment webhooks and the local mock hosted-payment page (demo mode only)."""
from __future__ import annotations

import html
import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Order, Payment
from ..services import orders as order_svc
from ..services.payments import MockGateway, verify_signature
from ..utils import fils_to_kwd

router = APIRouter(tags=["payments"])


@router.post("/api/v1/payments/webhook/{provider}")
async def webhook(provider: str, request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    if not verify_signature(body, request.headers.get("x-signature")):
        raise HTTPException(401, detail={"code": "bad_signature", "message": "Invalid webhook signature"})
    return order_svc.process_webhook(db, provider, json.loads(body))


def _mock_only():
    if settings.payment_gateway != "mock" or settings.is_production:
        raise HTTPException(404)


@router.get("/pay/mock/{ref}", response_class=HTMLResponse, dependencies=[Depends(_mock_only)])
def mock_page(ref: str, db: Session = Depends(get_db), ret: str = Query("/app/", alias="return")):
    if not ret.startswith("/") or ret.startswith("//"):
        ret = "/app/"  # prevent open redirects
    pay = db.scalar(select(Payment).where(Payment.provider_ref == ref))
    if not pay:
        raise HTTPException(404)
    order = db.get(Order, pay.order_id)
    r = html.escape(ref)
    return f"""<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1">
<title>Mock KNET payment</title><style>body{{font-family:system-ui;background:#F8FAFC;display:grid;place-items:center;min-height:100vh;margin:0}}
.c{{background:#fff;border-radius:20px;padding:28px;max-width:360px;box-shadow:0 10px 30px #0001;text-align:center}}
.b{{display:block;width:100%;padding:14px;border-radius:12px;border:0;font-size:16px;margin-top:10px;cursor:pointer}}
.ok{{background:#059669;color:#fff}}.no{{background:#FEE2E2;color:#DC2626}}small{{color:#64748b}}</style></head>
<body><div class=c><div style="font-size:12px;color:#DC2626;font-weight:700">DEMO — NO REAL MONEY</div>
<h2>KNET / Card (simulated)</h2><p>Order {html.escape(order.code)}</p><h1>KWD {fils_to_kwd(pay.amount_fils)}</h1>
<button class="b ok" onclick="go('CAPTURED')">Approve payment</button><button class="b no" onclick="go('FAILED')">Decline</button>
<small>In production this page is hosted by the licensed payment gateway.</small></div>
<script>async function go(s){{await fetch('/pay/mock/{r}/complete?status='+s,{{method:'POST'}});
location.href={json.dumps(ret)};}}</script></body></html>"""


@router.post("/pay/mock/{ref}/complete", dependencies=[Depends(_mock_only)])
def mock_complete(ref: str, status: str = "CAPTURED", db: Session = Depends(get_db)):
    """Simulates the provider calling our webhook with a correctly signed payload."""
    if status not in ("CAPTURED", "FAILED"):
        raise HTTPException(422)
    body, sig = MockGateway.build_webhook(ref, status)
    assert verify_signature(body, sig)
    return order_svc.process_webhook(db, "mock", json.loads(body))
