"""Load Kite credentials from env without inventing values."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class KiteCredentials:
    api_key: str | None
    api_secret: str | None
    access_token: str | None

    @property
    def market_data_ready(self) -> bool:
        """Quotes/historical need api_key + access_token."""
        return bool(self.api_key and self.access_token)

    @property
    def login_exchange_ready(self) -> bool:
        """Token exchange needs api_key + api_secret."""
        return bool(self.api_key and self.api_secret)

    def status_dict(self) -> dict:
        return {
            "provider": "zerodha_kite_connect",
            "api_key_present": bool(self.api_key),
            "api_secret_present": bool(self.api_secret),
            "access_token_present": bool(self.access_token),
            "market_data_ready": self.market_data_ready,
            "login_exchange_ready": self.login_exchange_ready,
            "note": (
                "Access token expires each trading morning; regenerate via Kite login flow."
                if self.api_key
                else "Add APP_KITE_* (or KITE_*) secrets to enable Path A."
            ),
        }


def _first(*names: str) -> str | None:
    for name in names:
        val = (os.environ.get(name) or "").strip()
        if val:
            return val
    return None


def load_kite_credentials() -> KiteCredentials:
    """
    Prefer APP_KITE_* (hosted secrets) then KITE_* (local .env).
    Never log secret values.
    """
    return KiteCredentials(
        api_key=_first("APP_KITE_API_KEY", "KITE_API_KEY"),
        api_secret=_first("APP_KITE_API_SECRET", "KITE_API_SECRET"),
        access_token=_first("APP_KITE_ACCESS_TOKEN", "KITE_ACCESS_TOKEN"),
    )
