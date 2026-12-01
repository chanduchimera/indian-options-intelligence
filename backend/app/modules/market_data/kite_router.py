"""Kite Path A status and diagnostics (no live orders)."""

from __future__ import annotations

from fastapi import APIRouter

from app.modules.market_data.kite.client import KiteClient, KiteClientError
from app.modules.market_data.kite.credentials import load_kite_credentials
from app.modules.market_data.kite.instruments import (
    KNOWN_LIMITATIONS,
    UNDERLYING_INDEX_KEYS,
    find_index,
    nearest_future,
)

router = APIRouter(prefix="/kite", tags=["kite"])


@router.get("/status")
async def kite_status() -> dict:
    creds = load_kite_credentials()
    client = KiteClient(creds)
    payload = {
        "path": "A",
        "provider": "zerodha_kite_connect",
        "credentials": creds.status_dict(),
        "configured": client.configured,
        "limitations": KNOWN_LIMITATIONS,
        "underlyings": list(UNDERLYING_INDEX_KEYS.keys()),
        "orders_enabled": False,
        "paper_only": True,
        "fallback": "fixture/live paper pack when Kite not configured",
    }
    if not client.configured:
        payload["live_probe"] = {"ok": False, "reason": "credentials_missing"}
        return payload
    try:
        # Lightweight probe: instruments CSV header only (full dump can be large).
        csv_text = client.fetch_instruments_csv("NSE")
        rows = client.parse_instruments(csv_text)
        nifty = find_index(rows, "NIFTY")
        bank = find_index(rows, "BANKNIFTY")
        # SENSEX is BSE — separate call
        bse_csv = client.fetch_instruments_csv("BSE")
        bse_rows = client.parse_instruments(bse_csv)
        sensex = find_index(bse_rows, "SENSEX")
        nfo = client.parse_instruments(client.fetch_instruments_csv("NFO"))
        fut = nearest_future(nfo, "NIFTY")
        payload["live_probe"] = {
            "ok": True,
            "nse_instrument_rows": len(rows),
            "resolved": {
                "NIFTY": nifty.as_dict() if nifty else None,
                "BANKNIFTY": bank.as_dict() if bank else None,
                "SENSEX": sensex.as_dict() if sensex else None,
                "NIFTY_near_fut": fut.as_dict() if fut else None,
            },
        }
    except KiteClientError as exc:
        payload["live_probe"] = {
            "ok": False,
            "reason": str(exc),
            "status_code": exc.status_code,
        }
    return payload
