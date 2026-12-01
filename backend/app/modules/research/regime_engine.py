"""Transparent market regime classifier (confidence score + mandatory PA gate)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.modules.research.premarket import PremarketReport
from app.modules.research.previous_session import PreviousSessionReport
from app.modules.strategy.types import Candle

RegimeLabel = Literal["BULLISH", "BEARISH", "SIDEWAYS", "HIGH_VOLATILITY_EVENT", "UNCERTAIN"]


@dataclass
class RegimeFactor:
    name: str
    vote: Literal["bullish", "bearish", "sideways", "volatile", "neutral"]
    weight: float
    evidence: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "vote": self.vote,
            "weight": self.weight,
            "evidence": self.evidence,
        }


@dataclass
class RegimeClassification:
    regime: RegimeLabel
    confidence: int  # 0-100
    factors: list[RegimeFactor] = field(default_factory=list)
    requires_price_action_confirmation: bool = True
    may_generate_directional_call: bool = False
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "regime": self.regime,
            "confidence": self.confidence,
            "factors": [f.as_dict() for f in self.factors],
            "requires_price_action_confirmation": self.requires_price_action_confirmation,
            "may_generate_directional_call": self.may_generate_directional_call,
            "notes": self.notes,
            "policy": "Weighted score alone never fires BUY CALL/PUT; PA confirmation required.",
        }


def _ema(values: list[float], period: int) -> float | None:
    if len(values) < period or period <= 0:
        return None
    k = 2 / (period + 1)
    ema = sum(values[:period]) / period
    for v in values[period:]:
        ema = v * k + ema * (1 - k)
    return ema


def _atr(candles: list[Candle], period: int = 14) -> float | None:
    if len(candles) < period + 1:
        return None
    trs: list[float] = []
    for i in range(1, len(candles)):
        c, p = candles[i], candles[i - 1]
        tr = max(c.high - c.low, abs(c.high - p.close), abs(c.low - p.close))
        trs.append(tr)
    window = trs[-period:]
    return sum(window) / len(window) if window else None


def _adx_proxy(candles: list[Candle], period: int = 14) -> float | None:
    """Lightweight DX proxy (not full Wilder ADX) for regime gating."""
    if len(candles) < period + 2:
        return None
    plus = []
    minus = []
    for i in range(1, len(candles)):
        up = candles[i].high - candles[i - 1].high
        down = candles[i - 1].low - candles[i].low
        plus.append(up if up > down and up > 0 else 0.0)
        minus.append(down if down > up and down > 0 else 0.0)
    atr = _atr(candles, period)
    if not atr or atr <= 0:
        return None
    plus_dm = sum(plus[-period:]) / period
    minus_dm = sum(minus[-period:]) / period
    plus_di = 100 * plus_dm / atr
    minus_di = 100 * minus_dm / atr
    denom = plus_di + minus_di
    if denom <= 0:
        return 0.0
    return abs(plus_di - minus_di) / denom * 100


def _vwap(candles: list[Candle]) -> float | None:
    num = den = 0.0
    for c in candles:
        typ = (c.high + c.low + c.close) / 3.0
        vol = c.volume or 0.0
        if vol <= 0:
            continue
        num += typ * vol
        den += vol
    return num / den if den else None


def classify_market_regime(
    *,
    daily_candles: list[Candle],
    candles_15m: list[Candle],
    candles_5m: list[Candle],
    previous: PreviousSessionReport | None = None,
    premarket: PremarketReport | None = None,
    india_vix: float | None = None,
) -> RegimeClassification:
    factors: list[RegimeFactor] = []
    notes: list[str] = []

    closes_d = [c.close for c in daily_candles]
    closes_15 = [c.close for c in candles_15m]
    last = closes_5m[-1] if (closes_5m := [c.close for c in candles_5m]) else (closes_15[-1] if closes_15 else None)

    ema20 = _ema(closes_15 or closes_d, 20)
    ema50 = _ema(closes_15 or closes_d, 50)
    if last is not None and ema20 is not None and ema50 is not None:
        if last > ema20 > ema50:
            factors.append(RegimeFactor("ema_stack_15m", "bullish", 1.2, f"price>{ema20:.2f}>{ema50:.2f}"))
        elif last < ema20 < ema50:
            factors.append(RegimeFactor("ema_stack_15m", "bearish", 1.2, f"price<{ema20:.2f}<{ema50:.2f}"))
        else:
            factors.append(RegimeFactor("ema_stack_15m", "sideways", 1.0, "EMA stack mixed"))
    else:
        factors.append(RegimeFactor("ema_stack_15m", "neutral", 0.5, "insufficient bars for EMA"))

    vwap = _vwap(candles_5m or candles_15m)
    if last is not None and vwap is not None:
        if last > vwap * 1.0005:
            factors.append(RegimeFactor("vwap", "bullish", 1.0, f"above VWAP {vwap:.2f}"))
        elif last < vwap * 0.9995:
            factors.append(RegimeFactor("vwap", "bearish", 1.0, f"below VWAP {vwap:.2f}"))
        else:
            factors.append(RegimeFactor("vwap", "sideways", 0.8, "at VWAP"))

    adx = _adx_proxy(candles_15m or daily_candles)
    if adx is not None:
        if adx < 18:
            factors.append(RegimeFactor("adx_proxy", "sideways", 1.1, f"ADX~{adx:.1f} weak trend"))
        elif adx >= 25:
            # direction from EMA
            vote = "neutral"
            for f in factors:
                if f.name == "ema_stack_15m" and f.vote in {"bullish", "bearish"}:
                    vote = f.vote
                    break
            factors.append(RegimeFactor("adx_proxy", vote if vote != "neutral" else "sideways", 1.0, f"ADX~{adx:.1f}"))
        else:
            factors.append(RegimeFactor("adx_proxy", "neutral", 0.6, f"ADX~{adx:.1f} transitional"))

    if previous:
        if previous.structure == "trending_up":
            factors.append(RegimeFactor("prev_session", "bullish", 0.7, previous.structure_evidence))
        elif previous.structure == "trending_down":
            factors.append(RegimeFactor("prev_session", "bearish", 0.7, previous.structure_evidence))
        elif previous.structure == "consolidating":
            factors.append(RegimeFactor("prev_session", "sideways", 0.8, previous.structure_evidence))
        elif previous.structure == "reversing":
            factors.append(RegimeFactor("prev_session", "neutral", 0.6, previous.structure_evidence))

    if premarket:
        if premarket.expected_volatility in {"elevated", "event"}:
            factors.append(
                RegimeFactor(
                    "premarket_vol",
                    "volatile",
                    1.5,
                    f"vol={premarket.expected_volatility}; events={premarket.scheduled_events}",
                )
            )
        if premarket.global_alignment == "aligned_bullish":
            factors.append(RegimeFactor("global", "bullish", 0.5, "global aligned bullish"))
        elif premarket.global_alignment == "aligned_bearish":
            factors.append(RegimeFactor("global", "bearish", 0.5, "global aligned bearish"))
        elif premarket.global_alignment == "mixed":
            factors.append(RegimeFactor("global", "neutral", 0.4, "global mixed"))

    if india_vix is not None and india_vix >= 20:
        factors.append(RegimeFactor("india_vix", "volatile", 1.2, f"VIX={india_vix}"))

    # Score
    score = {"bullish": 0.0, "bearish": 0.0, "sideways": 0.0, "volatile": 0.0}
    for f in factors:
        if f.vote in score:
            score[f.vote] += f.weight

    if score["volatile"] >= 1.5 and score["volatile"] >= max(score["bullish"], score["bearish"], score["sideways"]):
        regime: RegimeLabel = "HIGH_VOLATILITY_EVENT"
    else:
        ranked = sorted(
            [("BULLISH", score["bullish"]), ("BEARISH", score["bearish"]), ("SIDEWAYS", score["sideways"])],
            key=lambda x: x[1],
            reverse=True,
        )
        top, top_s = ranked[0]
        second_s = ranked[1][1]
        if top_s < 1.0 or (top_s - second_s) < 0.4:
            regime = "UNCERTAIN"
        else:
            regime = top  # type: ignore[assignment]

    total = sum(score.values()) or 1.0
    lead = max(score["bullish"], score["bearish"], score["sideways"], score["volatile"])
    confidence = int(max(0, min(100, round(100 * lead / total))))

    # Directional calls only if regime clear and confidence decent — still needs PA
    may_call = regime in {"BULLISH", "BEARISH"} and confidence >= 55
    if regime in {"SIDEWAYS", "UNCERTAIN", "HIGH_VOLATILITY_EVENT"}:
        notes.append("Default action WAIT unless an independently validated sideways reversal setup fires.")
    notes.append("Price-action confirmation is mandatory before any BUY CALL/PUT.")

    return RegimeClassification(
        regime=regime,
        confidence=confidence,
        factors=factors,
        requires_price_action_confirmation=True,
        may_generate_directional_call=may_call,
        notes=notes,
    )
