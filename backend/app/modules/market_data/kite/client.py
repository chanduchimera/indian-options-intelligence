"""Minimal Kite Connect HTTP client using documented endpoints only."""

from __future__ import annotations

import csv
import hashlib
import io
from datetime import datetime
from typing import Any

import httpx

from app.modules.market_data.kite.credentials import KiteCredentials, load_kite_credentials

KITE_API_ROOT = "https://api.kite.trade"
KITE_VERSION = "3"


class KiteClientError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, payload: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


class KiteClient:
    """
    Thin wrapper over official Kite Connect REST endpoints.
    Does not place orders. Falls back to unconfigured mode without credentials.
    """

    provider_id = "kite"

    def __init__(
        self,
        credentials: KiteCredentials | None = None,
        *,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.credentials = credentials or load_kite_credentials()
        self.timeout = timeout
        self._transport = transport

    @property
    def configured(self) -> bool:
        return self.credentials.market_data_ready

    def _headers(self) -> dict[str, str]:
        if not self.configured:
            raise KiteClientError("Kite credentials not configured (api_key + access_token required)")
        return {
            "X-Kite-Version": KITE_VERSION,
            "Authorization": f"token {self.credentials.api_key}:{self.credentials.access_token}",
        }

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout, transport=self._transport)

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._client() as client:
            resp = client.get(f"{KITE_API_ROOT}{path}", headers=self._headers(), params=params)
        try:
            data = resp.json()
        except Exception as exc:  # noqa: BLE001
            raise KiteClientError(f"Invalid JSON from Kite ({resp.status_code})", status_code=resp.status_code) from exc
        if resp.status_code >= 400 or data.get("status") == "error":
            message = data.get("message") if isinstance(data, dict) else str(data)
            raise KiteClientError(str(message or f"HTTP {resp.status_code}"), status_code=resp.status_code, payload=data)
        return data

    def exchange_request_token(self, request_token: str) -> dict[str, Any]:
        """POST /session/token — requires api_secret. Returns access_token payload."""
        creds = self.credentials
        if not creds.login_exchange_ready:
            raise KiteClientError("api_key + api_secret required to exchange request_token")
        checksum = hashlib.sha256(
            f"{creds.api_key}{request_token}{creds.api_secret}".encode("utf-8")
        ).hexdigest()
        with self._client() as client:
            resp = client.post(
                f"{KITE_API_ROOT}/session/token",
                data={
                    "api_key": creds.api_key,
                    "request_token": request_token,
                    "checksum": checksum,
                },
                headers={"X-Kite-Version": KITE_VERSION},
            )
        data = resp.json()
        if resp.status_code >= 400 or data.get("status") == "error":
            raise KiteClientError(str(data.get("message") or resp.text), status_code=resp.status_code, payload=data)
        return data.get("data") or {}

    def fetch_instruments_csv(self, exchange: str | None = None) -> str:
        path = f"/instruments/{exchange}" if exchange else "/instruments"
        with self._client() as client:
            resp = client.get(f"{KITE_API_ROOT}{path}", headers=self._headers())
        if resp.status_code >= 400:
            raise KiteClientError(f"instruments HTTP {resp.status_code}", status_code=resp.status_code, payload=resp.text[:500])
        return resp.text

    def parse_instruments(self, csv_text: str) -> list[dict[str, str]]:
        reader = csv.DictReader(io.StringIO(csv_text))
        return [dict(row) for row in reader]

    def get_quote(self, *instrument_keys: str) -> dict[str, Any]:
        """instrument_keys like NSE:NIFTY 50 or NFO:NIFTY25DECFUT"""
        if not instrument_keys:
            return {}
        params = [("i", key) for key in instrument_keys]
        data = self._get_json("/quote", params=params)
        return data.get("data") or {}

    def get_ltp(self, *instrument_keys: str) -> dict[str, Any]:
        params = [("i", key) for key in instrument_keys]
        data = self._get_json("/quote/ltp", params=params)
        return data.get("data") or {}

    def get_historical(
        self,
        instrument_token: int | str,
        interval: str,
        start: datetime,
        end: datetime,
        *,
        continuous: bool = False,
        oi: bool = False,
    ) -> list[list[Any]]:
        """
        Returns raw candle arrays:
        [ts, o, h, l, c, volume] or [..., oi] when oi=True.
        """
        params = {
            "from": _fmt_kite_dt(start),
            "to": _fmt_kite_dt(end),
            "continuous": 1 if continuous else 0,
            "oi": 1 if oi else 0,
        }
        data = self._get_json(f"/instruments/historical/{instrument_token}/{interval}", params=params)
        candles = (data.get("data") or {}).get("candles") or []
        return candles


def _fmt_kite_dt(dt: datetime) -> str:
    # Kite expects Asia/Kolkata wall time strings without explicit TZ in many examples.
    if dt.tzinfo is not None:
        # Convert to IST offset display
        from datetime import timezone, timedelta

        ist = timezone(timedelta(hours=5, minutes=30))
        local = dt.astimezone(ist)
        return local.strftime("%Y-%m-%d %H:%M:%S")
    return dt.strftime("%Y-%m-%d %H:%M:%S")
