"""
Paper market pack — OI, India VIX, and chain availability for Setup 1 call generation.

TradingView widgets do not supply OI/VIX. This pack is the temporary paper source
until a licensed broker feed (e.g. Kite) is configured. Values are editable via API/UI
and clearly labeled as paper — never claimed as exchange-licensed live chain data.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STORE_PATH = Path(__file__).resolve().parents[3] / "data" / "market_pack.json"
_lock = threading.Lock()


@dataclass
class InstrumentPack:
    instrument: str
    last_price: float
    call_oi: float
    put_oi: float
    pcr: float
    vix: float
    vix_pct_change: float
    vix_regime: str
    option_chain_available: bool
    scenario: str  # bullish_trend | bearish_trend | sideways
    updated_at: str
    source: str = "paper_market_pack"
    note: str = "paper values for Setup 1 call generation"


DEFAULTS: dict[str, dict[str, Any]] = {
    "NIFTY": {
        "last_price": 24150.0,
        "call_oi": 1_150_000,
        "put_oi": 1_420_000,
        "pcr": 1.23,
        "vix": 13.8,
        "vix_pct_change": -1.5,
        "vix_regime": "normal",
        "option_chain_available": True,
        "scenario": "bullish_trend",
    },
    "BANKNIFTY": {
        "last_price": 51250.0,
        "call_oi": 980_000,
        "put_oi": 1_110_000,
        "pcr": 1.13,
        "vix": 14.2,
        "vix_pct_change": -0.8,
        "vix_regime": "normal",
        "option_chain_available": True,
        "scenario": "bullish_trend",
    },
    "SENSEX": {
        "last_price": 79200.0,
        "call_oi": 640_000,
        "put_oi": 710_000,
        "pcr": 1.11,
        "vix": 13.5,
        "vix_pct_change": -1.1,
        "vix_regime": "normal",
        "option_chain_available": True,
        "scenario": "bullish_trend",
    },
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_pack(instrument: str) -> InstrumentPack:
    instrument = instrument.upper()
    base = DEFAULTS.get(instrument, DEFAULTS["NIFTY"]).copy()
    return InstrumentPack(
        instrument=instrument,
        last_price=float(base["last_price"]),
        call_oi=float(base["call_oi"]),
        put_oi=float(base["put_oi"]),
        pcr=float(base["pcr"]),
        vix=float(base["vix"]),
        vix_pct_change=float(base["vix_pct_change"]),
        vix_regime=str(base["vix_regime"]),
        option_chain_available=bool(base["option_chain_available"]),
        scenario=str(base["scenario"]),
        updated_at=_now(),
    )


def _load_raw() -> dict[str, Any]:
    if not STORE_PATH.exists():
        return {}
    try:
        return json.loads(STORE_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _save_raw(data: dict[str, Any]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STORE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def ensure_seeded() -> dict[str, InstrumentPack]:
    with _lock:
        data = _load_raw()
        changed = False
        for sym in DEFAULTS:
            if sym not in data:
                data[sym] = asdict(_default_pack(sym))
                changed = True
        if changed or not STORE_PATH.exists():
            _save_raw(data)
        return {k: InstrumentPack(**v) for k, v in data.items()}


def list_packs() -> list[dict[str, Any]]:
    packs = ensure_seeded()
    return [asdict(p) for p in packs.values()]


def get_pack(instrument: str) -> InstrumentPack:
    instrument = instrument.upper()
    packs = ensure_seeded()
    if instrument in packs:
        return packs[instrument]
    pack = _default_pack(instrument)
    upsert_pack(pack)
    return pack


def upsert_pack(pack: InstrumentPack) -> InstrumentPack:
    pack.instrument = pack.instrument.upper()
    pack.updated_at = _now()
    if pack.put_oi and pack.call_oi:
        pack.pcr = round(pack.put_oi / pack.call_oi, 4)
    with _lock:
        data = _load_raw()
        data[pack.instrument] = asdict(pack)
        _save_raw(data)
    return pack


def update_pack(instrument: str, patch: dict[str, Any]) -> InstrumentPack:
    current = get_pack(instrument)
    allowed = {
        "last_price",
        "call_oi",
        "put_oi",
        "pcr",
        "vix",
        "vix_pct_change",
        "vix_regime",
        "option_chain_available",
        "scenario",
        "note",
    }
    for k, v in patch.items():
        if k in allowed and v is not None:
            setattr(current, k, v)
    return upsert_pack(current)
