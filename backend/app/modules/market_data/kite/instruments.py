"""Resolve NIFTY / BANKNIFTY / SENSEX instruments from Kite CSV dump."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable


UNDERLYING_INDEX_KEYS = {
    "NIFTY": {"exchange": "NSE", "tradingsymbol_candidates": ("NIFTY 50", "NIFTY50")},
    "BANKNIFTY": {"exchange": "NSE", "tradingsymbol_candidates": ("NIFTY BANK", "BANKNIFTY")},
    "SENSEX": {"exchange": "BSE", "tradingsymbol_candidates": ("SENSEX",)},
}

FO_SEGMENTS = {
    "NIFTY": ("NFO", "NIFTY"),
    "BANKNIFTY": ("NFO", "BANKNIFTY"),
    "SENSEX": ("BFO", "SENSEX"),
}


@dataclass
class ResolvedInstrument:
    underlying: str
    kind: str  # index|future|option
    exchange: str
    tradingsymbol: str
    instrument_token: int
    lot_size: int
    tick_size: float
    expiry: str | None = None
    strike: float | None = None
    option_type: str | None = None  # CE|PE

    def quote_key(self) -> str:
        return f"{self.exchange}:{self.tradingsymbol}"

    def as_dict(self) -> dict:
        return {
            "underlying": self.underlying,
            "kind": self.kind,
            "exchange": self.exchange,
            "tradingsymbol": self.tradingsymbol,
            "instrument_token": self.instrument_token,
            "lot_size": self.lot_size,
            "tick_size": self.tick_size,
            "expiry": self.expiry,
            "strike": self.strike,
            "option_type": self.option_type,
            "quote_key": self.quote_key(),
        }


def _token(row: dict) -> int:
    return int(float(row.get("instrument_token") or 0))


def _lot(row: dict) -> int:
    try:
        return int(float(row.get("lot_size") or 0))
    except ValueError:
        return 0


def _tick(row: dict) -> float:
    try:
        return float(row.get("tick_size") or 0)
    except ValueError:
        return 0.0


def find_index(rows: Iterable[dict], underlying: str) -> ResolvedInstrument | None:
    meta = UNDERLYING_INDEX_KEYS.get(underlying.upper())
    if not meta:
        return None
    candidates = {c.upper() for c in meta["tradingsymbol_candidates"]}
    exchange = meta["exchange"]
    for row in rows:
        if (row.get("exchange") or "").upper() != exchange:
            continue
        sym = (row.get("tradingsymbol") or "").strip()
        if sym.upper() in candidates:
            return ResolvedInstrument(
                underlying=underlying.upper(),
                kind="index",
                exchange=exchange,
                tradingsymbol=sym,
                instrument_token=_token(row),
                lot_size=_lot(row) or 1,
                tick_size=_tick(row) or 0.05,
            )
    return None


def _parse_expiry(value: str | None) -> date | None:
    if not value:
        return None
    value = value.strip()
    from datetime import datetime

    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def nearest_future(rows: Iterable[dict], underlying: str, *, as_of: date | None = None) -> ResolvedInstrument | None:
    segment_exchange, name = FO_SEGMENTS[underlying.upper()]
    as_of = as_of or date.today()
    futures: list[tuple[date, dict]] = []
    for row in rows:
        if (row.get("exchange") or "").upper() != segment_exchange:
            continue
        if (row.get("instrument_type") or "").upper() != "FUT":
            continue
        if (row.get("name") or "").upper() != name:
            continue
        exp = _parse_expiry(row.get("expiry"))
        if exp is None or exp < as_of:
            continue
        futures.append((exp, row))
    if not futures:
        return None
    futures.sort(key=lambda x: x[0])
    exp, row = futures[0]
    return ResolvedInstrument(
        underlying=underlying.upper(),
        kind="future",
        exchange=segment_exchange,
        tradingsymbol=row["tradingsymbol"],
        instrument_token=_token(row),
        lot_size=_lot(row),
        tick_size=_tick(row),
        expiry=exp.isoformat(),
    )


def option_chain_slice(
    rows: Iterable[dict],
    underlying: str,
    *,
    expiry: str,
    spot: float,
    strikes_each_side: int = 5,
) -> list[ResolvedInstrument]:
    """ATM ± N CE/PE for a given expiry (YYYY-MM-DD). Never invents strikes."""
    segment_exchange, name = FO_SEGMENTS[underlying.upper()]
    options: list[ResolvedInstrument] = []
    for row in rows:
        if (row.get("exchange") or "").upper() != segment_exchange:
            continue
        if (row.get("name") or "").upper() != name:
            continue
        itype = (row.get("instrument_type") or "").upper()
        if itype not in {"CE", "PE"}:
            continue
        exp = _parse_expiry(row.get("expiry"))
        if exp is None or exp.isoformat() != expiry:
            continue
        try:
            strike = float(row.get("strike") or 0)
        except ValueError:
            continue
        options.append(
            ResolvedInstrument(
                underlying=underlying.upper(),
                kind="option",
                exchange=segment_exchange,
                tradingsymbol=row["tradingsymbol"],
                instrument_token=_token(row),
                lot_size=_lot(row),
                tick_size=_tick(row),
                expiry=exp.isoformat(),
                strike=strike,
                option_type=itype,
            )
        )
    if not options:
        return []
    strikes = sorted({o.strike for o in options if o.strike is not None})
    if not strikes:
        return []
    atm = min(strikes, key=lambda s: abs(s - spot))
    atm_idx = strikes.index(atm)
    lo = max(0, atm_idx - strikes_each_side)
    hi = min(len(strikes), atm_idx + strikes_each_side + 1)
    allowed = set(strikes[lo:hi])
    return [o for o in options if o.strike in allowed]


KNOWN_LIMITATIONS = [
    "Expired option contracts have no historical candles on Kite.",
    "Continuous historical mode is day candles for futures only.",
    "Instrument tokens for expired contracts must be archived while live.",
    "Access token expires every trading morning.",
]
