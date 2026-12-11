import pytest

from app.config import Settings
from conftest import login


def test_kuwait_phone_validation(client):
    for bad in ["12345678", "+96512345678", "+97150000000", "abc"]:
        r = client.post("/api/v1/auth/otp/request", json={"phone": bad})
        assert r.status_code == 422, bad
        assert r.json()["error"]["code"] == "invalid_phone"
    for good in ["55123456", "+965 6612 3456", "0096599123456", "96541234567"]:
        r = client.post("/api/v1/auth/otp/request", json={"phone": good})
        assert r.status_code == 200, (good, r.text)


def test_otp_login_creates_customer(client):
    r = client.post("/api/v1/auth/otp/request", json={"phone": "+96599887766"}).json()
    assert "dev_code" in r and len(r["dev_code"]) == 6
    v = client.post("/api/v1/auth/otp/verify", json={"phone": "99887766", "code": r["dev_code"], "name": "Sara"})
    assert v.status_code == 200
    body = v.json()
    assert body["is_new_user"] is True and body["user"]["role"] == "customer"
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['token']}"}).json()
    assert me["phone"] == "+96599887766" and me["rewards"]["level"]["slug"] == "food_saver"


def test_otp_wrong_code_lockout_and_cooldown(client):
    client.post("/api/v1/auth/otp/request", json={"phone": "55000111"})
    again = client.post("/api/v1/auth/otp/request", json={"phone": "55000111"})
    assert again.status_code == 429 and again.json()["error"]["code"] == "otp_cooldown"
    for i in range(5):
        r = client.post("/api/v1/auth/otp/verify", json={"phone": "55000111", "code": "000000"})
        assert r.status_code == 400
    r = client.post("/api/v1/auth/otp/verify", json={"phone": "55000111", "code": "000000"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "otp_locked"


def test_email_register_login_logout_delete(client):
    r = client.post("/api/v1/auth/register", json={"name": "Lina", "email": "lina@example.com", "password": "Str0ngPass!",
                                                   "privacy_consent": True})
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    dup = client.post("/api/v1/auth/register", json={"name": "Lina", "email": "LINA@example.com",
                                                     "password": "Str0ngPass!", "privacy_consent": True})
    assert dup.status_code == 409
    bad = client.post("/api/v1/auth/login", json={"login": "lina@example.com", "password": "wrong-pass"})
    assert bad.status_code == 401
    ok = client.post("/api/v1/auth/login", json={"login": "lina@example.com", "password": "Str0ngPass!"})
    assert ok.status_code == 200
    assert client.delete("/api/v1/auth/me", headers=h).status_code == 200
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401
    again = client.post("/api/v1/auth/login", json={"login": "lina@example.com", "password": "Str0ngPass!"})
    assert again.status_code == 401  # personal data anonymised


def test_password_reset_revokes_sessions(client):
    h = login(client, "customer@demo.foodsave.kw")
    tok = client.post("/api/v1/auth/password/forgot?email=customer@demo.foodsave.kw").json()["dev_reset_token"]
    assert client.post("/api/v1/auth/password/reset", json={"token": tok, "password": "NewPass123!"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401
    login_new = client.post("/api/v1/auth/login", json={"login": "customer@demo.foodsave.kw", "password": "NewPass123!"})
    assert login_new.status_code == 200


def test_role_boundaries(client, customer, merchant, admin):
    assert client.get("/api/v1/admin/dashboard", headers=customer).status_code == 403
    assert client.get("/api/v1/admin/dashboard", headers=merchant).status_code == 403
    assert client.get("/api/v1/merchant/dashboard", headers=customer).status_code == 403
    assert client.get("/api/v1/admin/dashboard", headers=admin).status_code == 200
    assert client.get("/api/v1/admin/dashboard").status_code == 401
    # admin cannot change settings (super_admin only)
    assert client.put("/api/v1/admin/settings/x", json={"a": 1}, headers=admin).status_code == 403
    sa = login(client, "superadmin@demo.foodsave.kw")
    assert client.put("/api/v1/admin/settings/x", json={"a": 1}, headers=sa).status_code == 200


def test_production_refuses_insecure_config():
    s = Settings()
    s.app_env = "production"
    with pytest.raises(RuntimeError) as e:
        s.validate()
    assert "OTP_DEV_MODE" in str(e.value) and "PAYMENT_GATEWAY" in str(e.value)


def test_production_never_returns_dev_otp(client, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "app_env", "production")
    r = client.post("/api/v1/auth/otp/request", json={"phone": "55443322"})
    assert r.status_code == 200 and "dev_code" not in r.json()
