"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: str
    access_token_ttl_minutes: int
    max_failed_logins: int
    lockout_minutes: int
    mpesa_env: str
    sms_provider: str

    @classmethod
    def load(cls) -> "Settings":
        return cls(
            database_url=os.getenv("DATABASE_URL", "sqlite:///./chama.db"),
            secret_key=os.getenv("SECRET_KEY", "dev-insecure-change-me"),
            access_token_ttl_minutes=_int("ACCESS_TOKEN_TTL_MINUTES", 30),
            max_failed_logins=_int("MAX_FAILED_LOGINS", 5),
            lockout_minutes=_int("LOCKOUT_MINUTES", 15),
            mpesa_env=os.getenv("MPESA_ENV", "sandbox"),
            sms_provider=os.getenv("SMS_PROVIDER", "console"),
        )


settings = Settings.load()