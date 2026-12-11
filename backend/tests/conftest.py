import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="foodsave-test-")
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.sqlite")
os.environ["APP_ENV"] = "testing"
os.environ["DEMO_AUTO_REFRESH"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import limiter  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    limiter.reset()
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    s = SessionLocal()
    yield s
    s.close()


def login(client, who: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"login": who, "password": "Demo@12345"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def customer(client):
    return login(client, "customer@demo.foodsave.kw")


@pytest.fixture
def merchant(client):
    return login(client, "merchant@demo.foodsave.kw")  # Al Bahar Bakery (Demo)


@pytest.fixture
def admin(client):
    return login(client, "admin@demo.foodsave.kw")


def first_listing_of_merchant(client, merchant_id: int = 1) -> dict:
    r = client.get(f"/api/v1/listings?merchant_id={merchant_id}")
    return r.json()["data"][0]


def buy(client, headers, listing_id, qty=1, method="knet", pay=True, key=None):
    r = client.post("/api/v1/cart/items", json={"listing_id": listing_id, "quantity": qty, "replace_cart": True},
                    headers=headers)
    assert r.status_code == 200, r.text
    body = {"payment_method": method}
    if key:
        body["idempotency_key"] = key
    co = client.post("/api/v1/checkout", json=body, headers=headers)
    assert co.status_code == 200, co.text
    co = co.json()
    if pay and co["payment"]:
        r = client.post(f"/pay/mock/{co['payment']['provider_ref']}/complete?status=CAPTURED")
        assert r.json()["status"] == "order_paid"
    return co
