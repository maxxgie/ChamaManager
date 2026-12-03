"""SMS provider abstraction. Console provider for dev/tests; HTTP stub for live."""
from __future__ import annotations

from typing import Protocol

from server.core.config import settings


class SmsProvider(Protocol):
    name: str

    def send(self, phone: str, body: str) -> str:
        """Send an SMS and return a provider reference."""
        ...


class ConsoleSmsProvider:
    """Prints to console; used in development and tests."""

    name = "console"

    def send(self, phone: str, body: str) -> str:
        # In a real deployment this would be logged, not printed.
        return f"console-{abs(hash((phone, body))) % 1_000_000:06d}"


class HttpSmsProvider:
    """Placeholder for an HTTP SMS gateway (Africa's Talking, Twilio, etc.)."""

    name = "http"

    def __init__(self, api_key: str, sender_id: str = "CHAMA"):
        self.api_key = api_key
        self.sender_id = sender_id

    def send(self, phone: str, body: str) -> str:  # pragma: no cover - network
        raise NotImplementedError("Configure an HTTP SMS gateway to enable live SMS")


def get_sms_provider() -> SmsProvider:
    if settings.sms_provider == "http":
        import os

        return HttpSmsProvider(api_key=os.getenv("SMS_API_KEY", ""))
    return ConsoleSmsProvider()