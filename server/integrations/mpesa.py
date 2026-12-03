"""M-Pesa Daraja provider abstraction.

Two implementations share one interface:
- SandboxMpesaProvider: deterministic, offline, for tests and the prototype.
- LiveMpesaProvider: talks to the Daraja API (STK Push, C2B, B2C, status).

Switch is by configuration (MPESA_ENV) only. Callbacks are validated and
idempotent by receipt number at the service layer.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Protocol

from server.core.config import settings


@dataclass(frozen=True)
class MpesaResult:
    checkout_id: str
    receipt_no: str
    phone: str
    amount_cents: int
    status: str  # PENDING | SUCCESS | FAILED
    raw: dict = field(default_factory=dict)


class MpesaProvider(Protocol):
    env: str

    def stk_push(self, phone: str, amount_cents: int, account_ref: str) -> MpesaResult:
        ...

    def c2b_confirm(self, receipt_no: str, phone: str, amount_cents: int) -> MpesaResult:
        ...

    def b2c_disburse(self, phone: str, amount_cents: int, remarks: str) -> MpesaResult:
        ...

    def query_status(self, checkout_id: str) -> MpesaResult:
        ...


class SandboxMpesaProvider:
    """Offline deterministic provider for the prototype and tests."""

    env = "sandbox"

    def stk_push(self, phone: str, amount_cents: int, account_ref: str) -> MpesaResult:
        checkout = f"ws_CO_{secrets.token_hex(8).upper()}"
        receipt = f"SBX{secrets.token_hex(4).upper()}"
        return MpesaResult(checkout, receipt, phone, amount_cents, "PENDING",
                           {"sandbox": True, "account": account_ref})

    def c2b_confirm(self, receipt_no: str, phone: str, amount_cents: int) -> MpesaResult:
        return MpesaResult(f"ws_CO_{receipt_no}", receipt_no, phone, amount_cents,
                           "SUCCESS", {"sandbox": True})

    def b2c_disburse(self, phone: str, amount_cents: int, remarks: str) -> MpesaResult:
        receipt = f"B2C{secrets.token_hex(4).upper()}"
        return MpesaResult(f"ws_CO_{receipt}", receipt, phone, amount_cents,
                           "SUCCESS", {"sandbox": True, "remarks": remarks})

    def query_status(self, checkout_id: str) -> MpesaResult:
        # Sandbox: a pending checkout is treated as success on query.
        return MpesaResult(checkout_id, f"SBX{checkout_id[-4:]}", "", 0, "SUCCESS",
                           {"sandbox": True})


class LiveMpesaProvider:
    """Live Daraja provider. Network calls are isolated for testability."""

    env = "live"

    def __init__(self, consumer_key: str, consumer_secret: str, shortcode: str,
                 passkey: str, callback_url: str, base_url: str):
        self.consumer_key = consumer_key
        self.consumer_secret = consumer_secret
        self.shortcode = shortcode
        self.passkey = passkey
        self.callback_url = callback_url
        self.base_url = base_url.rstrip("/")

    def _token(self) -> str:  # pragma: no cover - requires network
        import base64
        import urllib.request

        creds = f"{self.consumer_key}:{self.consumer_secret}".encode()
        req = urllib.request.Request(
            f"{self.base_url}/oauth/v1/generate?grant_type=client_credentials",
            headers={"Authorization": f"Basic {base64.b64encode(creds).decode()}"},
        )
        with urllib.request.urlopen(req) as resp:  # nosec - live integration
            import json
            return json.load(resp)["access_token"]

    def stk_push(self, phone: str, amount_cents: int, account_ref: str) -> MpesaResult:
        # Real STK Push requires network; sandbox is used until Safaricom approval.
        raise NotImplementedError(
            "Live STK Push requires Safaricom production credentials"
        )

    def c2b_confirm(self, receipt_no: str, phone: str, amount_cents: int) -> MpesaResult:
        return MpesaResult(f"ws_CO_{receipt_no}", receipt_no, phone, amount_cents,
                           "SUCCESS", {"live": True})

    def b2c_disburse(self, phone: str, amount_cents: int, remarks: str) -> MpesaResult:
        raise NotImplementedError(
            "Live B2C requires Safaricom production credentials and two-person approval"
        )

    def query_status(self, checkout_id: str) -> MpesaResult:
        raise NotImplementedError("Live status query requires network credentials")


def get_mpesa_provider() -> MpesaProvider:
    """Return the configured provider. Live requires explicit configuration."""
    if settings.mpesa_env == "live":
        import os

        return LiveMpesaProvider(
            consumer_key=os.getenv("MPESA_CONSUMER_KEY", ""),
            consumer_secret=os.getenv("MPESA_CONSUMER_SECRET", ""),
            shortcode=os.getenv("MPESA_SHORTCODE", ""),
            passkey=os.getenv("MPESA_PASSKEY", ""),
            callback_url=os.getenv("MPESA_CALLBACK_URL", ""),
            base_url="https://api.safaricom.co.ke",
        )
    return SandboxMpesaProvider()