"""Payment gateway abstraction.

`MockGateway` simulates a provider-hosted KNET/card page for local demos.
Production adapters (e.g. MyFatoorah or Tap, which offer KNET) implement the same interface:
create a hosted session, then confirm via a signed webhook. Raw card data never touches our servers.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets

from ..config import settings


def sign_payload(body: bytes, secret: str | None = None) -> str:
    return hmac.new((secret or settings.payment_webhook_secret).encode(), body, hashlib.sha256).hexdigest()


def verify_signature(body: bytes, signature: str | None) -> bool:
    if not signature:
        return False
    return hmac.compare_digest(sign_payload(body), signature)


class PaymentGateway:
    name = "base"

    def create_session(self, *, order_code: str, amount_fils: int, method: str, return_url: str) -> dict:
        raise NotImplementedError

    def refund(self, *, provider_ref: str, amount_fils: int) -> dict:
        raise NotImplementedError


class MockGateway(PaymentGateway):
    name = "mock"

    def create_session(self, *, order_code: str, amount_fils: int, method: str, return_url: str) -> dict:
        ref = "MOCK-" + secrets.token_hex(8).upper()
        return {"provider_ref": ref, "redirect_url": f"/pay/mock/{ref}?return={return_url}", "method": method}

    def refund(self, *, provider_ref: str, amount_fils: int) -> dict:
        return {"status": "processed", "refund_ref": "MRF-" + secrets.token_hex(6).upper()}

    @staticmethod
    def build_webhook(provider_ref: str, status: str = "CAPTURED") -> tuple[bytes, str]:
        body = json.dumps({"event_id": "evt_" + secrets.token_hex(8), "provider_ref": provider_ref,
                           "status": status}).encode()
        return body, sign_payload(body)


class HostedGatewayStub(PaymentGateway):
    """Placeholder for a real Kuwait gateway. Fill in with the provider's SDK/API once contracted."""
    name = "hosted"

    def create_session(self, **kw):  # pragma: no cover
        raise RuntimeError("Configure a real payment provider (see docs/PAYMENTS.md)")

    def refund(self, **kw):  # pragma: no cover
        raise RuntimeError("Configure a real payment provider (see docs/PAYMENTS.md)")


def gateway() -> PaymentGateway:
    return MockGateway() if settings.payment_gateway == "mock" else HostedGatewayStub()
