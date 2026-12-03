"""Integration providers: M-Pesa (Daraja) and SMS.

Sandbox first; live switch by configuration only. Callbacks are idempotent by
M-Pesa receipt number so each payment posts exactly once.
"""
from server.integrations.mpesa import (
    MpesaProvider,
    SandboxMpesaProvider,
    LiveMpesaProvider,
    MpesaResult,
    get_mpesa_provider,
)
from server.integrations.sms import SmsProvider, ConsoleSmsProvider, get_sms_provider

__all__ = [
    "MpesaProvider",
    "SandboxMpesaProvider",
    "LiveMpesaProvider",
    "MpesaResult",
    "get_mpesa_provider",
    "SmsProvider",
    "ConsoleSmsProvider",
    "get_sms_provider",
]