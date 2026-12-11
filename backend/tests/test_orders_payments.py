import json
import threading
from datetime import timedelta

from sqlalchemy import select

from app.db import SessionLocal
from app.models import InventoryReservation, Order, PushLog, SurplusListing
from app.services import inventory
from app.services.inventory import expire_reservations
from app.services.payments import MockGateway, sign_payload
from app.utils import utcnow
from conftest import buy, first_listing_of_merchant, login


def test_full_rescue_flow_updates_impact_and_rewards(client, customer, merchant):
    before = client.get("/api/v1/me/impact", headers=customer).json()
    pts_before = client.get("/api/v1/me/rewards", headers=customer).json()["points"]
    l = first_listing_of_merchant(client, 1)
    co = buy(client, customer, l["id"], qty=2)
    oid = co["order"]["id"]
    o = client.get(f"/api/v1/orders/{oid}", headers=customer).json()
    assert o["status"] == "paid" and len(o["pickup"]["pin"]) == 6
    assert client.get(f"/api/v1/orders/{oid}/qr.svg", headers=customer).headers["content-type"] == "image/svg+xml"
    after_stock = client.get(f"/api/v1/listings/{l['id']}").json()["quantity_available"]
    assert after_stock == l["quantity_available"] - 2
    r = client.post("/api/v1/merchant/pickup/redeem", json={"qr_payload": o["pickup"]["qr_payload"]}, headers=merchant)
    assert r.status_code == 200 and r.json()["order"]["status"] == "collected"
    again = client.post("/api/v1/merchant/pickup/redeem", json={"qr_payload": o["pickup"]["qr_payload"]}, headers=merchant)
    assert again.status_code == 409
    after = client.get("/api/v1/me/impact", headers=customer).json()
    assert after["meals_rescued"] == before["meals_rescued"] + 2
    assert after["co2e_avoided_kg"] > before["co2e_avoided_kg"]
    assert client.get("/api/v1/me/rewards", headers=customer).json()["points"] == pts_before + 20
    rv = client.post(f"/api/v1/orders/{oid}/review", json={"rating": 5, "comment": "Great"}, headers=customer)
    assert rv.status_code == 200


def test_other_merchant_cannot_redeem_and_pin_lockout(client, customer):
    l = first_listing_of_merchant(client, 1)
    co = buy(client, customer, l["id"])
    other = login(client, "merchant1@demo.foodsave.kw")
    r = client.post("/api/v1/merchant/pickup/redeem", json={"order_code": co["order"]["code"], "pin": "123456"},
                    headers=other)
    assert r.status_code == 404
    owner = login(client, "merchant@demo.foodsave.kw")
    for _ in range(5):
        client.post("/api/v1/merchant/pickup/redeem", json={"order_code": co["order"]["code"], "pin": "000001"},
                    headers=owner)
    r = client.post("/api/v1/merchant/pickup/redeem", json={"order_code": co["order"]["code"], "pin": "000001"},
                    headers=owner)
    assert r.status_code == 423


def test_checkout_is_idempotent(client, customer):
    l = first_listing_of_merchant(client, 2)
    client.post("/api/v1/cart/items", json={"listing_id": l["id"], "quantity": 1}, headers=customer)
    a = client.post("/api/v1/checkout", json={"idempotency_key": "same-key-123"}, headers=customer).json()
    b = client.post("/api/v1/checkout", json={"idempotency_key": "same-key-123"}, headers=customer).json()
    assert a["order"]["id"] == b["order"]["id"] and b["replayed"] is True
    assert client.get(f"/api/v1/listings/{l['id']}").json()["quantity_available"] == l["quantity_available"] - 1


def test_webhook_security_and_dedup(client, customer):
    l = first_listing_of_merchant(client, 1)
    co = buy(client, customer, l["id"], pay=False)
    ref = co["payment"]["provider_ref"]
    body = json.dumps({"event_id": "evt_1", "provider_ref": ref, "status": "CAPTURED"}).encode()
    bad = client.post("/api/v1/payments/webhook/mock", content=body, headers={"x-signature": "nope"})
    assert bad.status_code == 401
    ok = client.post("/api/v1/payments/webhook/mock", content=body, headers={"x-signature": sign_payload(body)})
    assert ok.json()["status"] == "order_paid"
    dup = client.post("/api/v1/payments/webhook/mock", content=body, headers={"x-signature": sign_payload(body)})
    assert dup.json()["status"] == "duplicate_ignored"


def test_failed_payment_releases_inventory(client, customer):
    l = first_listing_of_merchant(client, 1)
    co = buy(client, customer, l["id"], qty=2, pay=False)
    r = client.post(f"/pay/mock/{co['payment']['provider_ref']}/complete?status=FAILED").json()
    assert r["status"] == "order_cancelled"
    assert client.get(f"/api/v1/listings/{l['id']}").json()["quantity_available"] == l["quantity_available"]


def test_unpaid_reservation_expires_and_late_payment_is_refunded(client, customer, db):
    l = first_listing_of_merchant(client, 1)
    co = buy(client, customer, l["id"], pay=False)
    for r in db.scalars(select(InventoryReservation).where(InventoryReservation.order_id == co["order"]["id"])):
        r.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert expire_reservations(db) == 1
    assert client.get(f"/api/v1/listings/{l['id']}").json()["quantity_available"] == l["quantity_available"]
    late = client.post(f"/pay/mock/{co['payment']['provider_ref']}/complete?status=CAPTURED").json()
    assert late["status"] == "auto_refunded"


def test_cancel_paid_order_refunds_and_restocks(client, customer):
    l = first_listing_of_merchant(client, 1)
    co = buy(client, customer, l["id"])
    r = client.post(f"/api/v1/orders/{co['order']['id']}/cancel", json={"reason": "plans changed"}, headers=customer)
    assert r.status_code == 200 and r.json()["status"] == "refunded"
    assert client.get(f"/api/v1/listings/{l['id']}").json()["quantity_available"] == l["quantity_available"]
    notes = client.get("/api/v1/notifications", headers=customer).json()["data"]
    assert any(n["kind"] == "refund_processed" for n in notes)


def test_coupon_and_cash_on_pickup(client, customer):
    l = first_listing_of_merchant(client, 2)
    client.post("/api/v1/cart/items", json={"listing_id": l["id"], "quantity": 1}, headers=customer)
    r = client.post("/api/v1/checkout", json={"payment_method": "cash", "coupon_code": "rescue10"}, headers=customer)
    assert r.status_code == 200, r.text
    o = r.json()["order"]
    assert o["status"] == "confirmed" and o["discount"]["fils"] == min(1000, l["price"]["fils"] // 10)
    assert "pickup" in o
    bad = client.post("/api/v1/cart/items", json={"listing_id": l["id"], "quantity": 1}, headers=customer)
    r = client.post("/api/v1/checkout", json={"coupon_code": "NOPE"}, headers=customer)
    assert r.status_code == 422 and r.json()["error"]["code"] == "coupon_invalid"


def test_cart_single_merchant_rule(client, customer):
    a, b = first_listing_of_merchant(client, 1), first_listing_of_merchant(client, 2)
    client.post("/api/v1/cart/items", json={"listing_id": a["id"]}, headers=customer)
    r = client.post("/api/v1/cart/items", json={"listing_id": b["id"]}, headers=customer)
    assert r.status_code == 409 and r.json()["error"]["code"] == "cart_merchant_conflict"
    r = client.post("/api/v1/cart/items", json={"listing_id": b["id"], "replace_cart": True}, headers=customer)
    assert r.status_code == 200 and r.json()["merchant"]["id"] == 2


def test_concurrent_buyers_never_oversell(db):
    """40 parallel reservations for a listing with 5 units → exactly 5 succeed, stock never negative."""
    l = db.scalar(select(SurplusListing).where(SurplusListing.status == "active"))
    l.quantity_available = 5
    db.commit()
    ok, fail = [], []
    lock = threading.Lock()

    def worker(i):
        s = SessionLocal()
        try:
            inventory.reserve(s, 1, l.id, 1)
            s.commit()
            with lock:
                ok.append(i)
        except inventory.OutOfStock:
            s.rollback()
            with lock:
                fail.append(i)
        finally:
            s.close()

    ts = [threading.Thread(target=worker, args=(i,)) for i in range(40)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    db.refresh(l)
    assert len(ok) == 5 and len(fail) == 35
    assert l.quantity_available == 0 and l.status == "sold_out"


def test_admin_recall_notifies_buyers_and_refund(client, customer, admin):
    l = first_listing_of_merchant(client, 1)
    co = buy(client, customer, l["id"])
    r = client.post("/api/v1/admin/recalls", json={"listing_id": l["id"], "reason": "Allergen labelling error"},
                    headers=admin)
    assert r.json()["affected_orders"] >= 1
    assert client.get(f"/api/v1/listings/{l['id']}").json()["status"] == "suspended"
    notes = client.get("/api/v1/notifications", headers=customer).json()["data"]
    assert any(n["kind"] == "recall" for n in notes)
    rf = client.post(f"/api/v1/admin/orders/{co['order']['id']}/refund", json={"reason": "recall"}, headers=admin)
    assert rf.json()["status"] == "refunded"


def test_marketing_push_respects_daily_cap(client, customer, db):
    from app.models import User
    from app.services.engagement import notify, prefs_for
    u = db.scalar(select(User).where(User.email == "customer@demo.foodsave.kw"))
    p = prefs_for(db, u.id)
    p.max_per_day, p.quiet_start, p.quiet_end = 2, "00:00", "00:01"
    db.commit()
    for _ in range(4):
        notify(db, u.id, "new_listing", ("t", "t"), ("b", "b"), marketing=True)
        db.commit()
    statuses = [x.status for x in db.scalars(select(PushLog).where(PushLog.user_id == u.id, PushLog.marketing.is_(True)))]
    assert statuses.count("suppressed_cap") >= 2
    # transactional messages always go out
    notify(db, u.id, "order_ready", ("t", "t"), ("b", "b"))
    db.commit()
    last = db.scalar(select(PushLog).where(PushLog.user_id == u.id).order_by(PushLog.id.desc()))
    assert last.status == "simulated"


def test_donation_flow(client, merchant):
    ch = login(client, "charity@demo.foodsave.kw")
    avail = client.get("/api/v1/donations/available", headers=ch).json()["data"]
    mine = [x for x in avail if x["merchant"]["id"] == 1]
    assert mine
    d = client.post("/api/v1/donations", json={"listing_id": mine[0]["id"], "quantity": 1, "safety_acknowledged": True},
                    headers=ch).json()
    assert client.post(f"/api/v1/donations/{d['id']}/approve", headers=merchant).json()["status"] == "approved"
    assert client.post(f"/api/v1/donations/{d['id']}/collect", headers=merchant).json()["status"] == "collected"
    assert client.get("/api/v1/impact").json()["donations_completed"] == 1
