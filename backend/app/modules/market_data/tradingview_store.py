"""
Temporary TradingView intake store.

TradingView does not offer a free official streaming quote API for arbitrary apps.
Temporary check path:
1) Official chart widgets in the UI (visual).
2) Alert webhooks / manual snapshot POSTs with last price + timestamps.

Never scrape TradingView pages.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STORE_PATH = Path(__file__).resolve().parents[3] / "data" / "tradingview_snapshots.json"
_lock = threading.Lock()


def _parse_ts(v: Any) -> datetime | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))


@dataclass
class TradingViewSnapshot:
    instrument: str  # NIFTY | BANKNIFTY | SENSEX
    symbol: str  # e.g. NSE:NIFTY
    last_price: float
    exchange_ts: datetime | None
    provider_ts: datetime | None
    received_ts: datetime
    source: str = "tradingview"
    interval: str | None = None
    note: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for k in ("exchange_ts", "provider_ts", "received_ts"):
            v = d.get(k)
            d[k] = v.isoformat() if isinstance(v, datetime) else v
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TradingViewSnapshot":
        return cls(
            instrument=str(data["instrument"]).upper(),
            symbol=str(data.get("symbol") or ""),
            last_price=float(data["last_price"]),
            exchange_ts=_parse_ts(data.get("exchange_ts")),
            provider_ts=_parse_ts(data.get("provider_ts")),
            received_ts=_parse_ts(data.get("received_ts")) or datetime.now(timezone.utc),
            source=str(data.get("source") or "tradingview"),
            interval=data.get("interval"),
            note=data.get("note"),
            raw=data.get("raw") or {},
        )


SYMBOL_MAP = {
    "NIFTY": "NSE:NIFTY",
    "BANKNIFTY": "NSE:BANKNIFTY",
    "SENSEX": "BSE:SENSEX",
}


def normalize_instrument(value: str) -> str:
    v = value.strip().upper().replace(" ", "")
    if v in {"NIFTY", "NIFTY50", "NIFTY_50"} or v.endswith(":NIFTY") or v.endswith(":NIFTY50"):
        return "NIFTY"
    if "BANK" in v and "NIFTY" in v:
        return "BANKNIFTY"
    if "SENSEX" in v:
        return "SENSEX"
    if v in SYMBOL_MAP:
        return v
    raise ValueError(f"Unsupported TradingView symbol/instrument: {value}")


def _load() -> dict[str, dict[str, Any]]:
    if not STORE_PATH.exists():
        return {}
    try:
        return json.loads(STORE_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _save(data: dict[str, dict[str, Any]]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STORE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def save_snapshot(snap: TradingViewSnapshot) -> TradingViewSnapshot:
    with _lock:
        data = _load()
        data[snap.instrument] = snap.to_dict()
        _save(data)
    return snap


def get_snapshot(instrument: str) -> TradingViewSnapshot | None:
    instrument = normalize_instrument(instrument)
    with _lock:
        data = _load()
    raw = data.get(instrument)
    if not raw:
        return None
    return TradingViewSnapshot.from_dict(raw)


def list_snapshots() -> list[dict[str, Any]]:
    with _lock:
        data = _load()
    return list(data.values())


def parse_tradingview_payload(payload: dict[str, Any] | str) -> TradingViewSnapshot:
    """
    Accepts structured JSON (manual or TradingView alert message).

    Recommended alert / manual body:
    {
      "instrument": "NIFTY",
      "symbol": "NSE:NIFTY",
      "last_price": 24150.25,
      "exchange_ts": "2026-11-30T10:35:00+05:30",
      "interval": "5"
    }
    """
    if isinstance(payload, str):
        payload = json.loads(payload)

    instrument_raw = payload.get("instrument") or payload.get("symbol") or payload.get("ticker")
    if not instrument_raw:
        raise ValueError("payload requires instrument or symbol")
    instrument = normalize_instrument(str(instrument_raw))
    symbol = str(payload.get("symbol") or SYMBOL_MAP.get(instrument, instrument))

    price = payload.get("last_price", payload.get("price", payload.get("close")))
    if price is None:
        raise ValueError("payload requires last_price / price / close")

    now = datetime.now(timezone.utc)
    return TradingViewSnapshot(
        instrument=instrument,
        symbol=symbol,
        last_price=float(price),
        exchange_ts=_parse_ts(payload.get("exchange_ts") or payload.get("time") or payload.get("timenow")),
        provider_ts=_parse_ts(payload.get("provider_ts")) or now,
        received_ts=now,
        source="tradingview",
        interval=str(payload.get("interval")) if payload.get("interval") is not None else None,
        note=str(payload.get("note") or "tradingview_webhook_or_manual"),
        raw=payload if isinstance(payload, dict) else {"message": payload},
    )
