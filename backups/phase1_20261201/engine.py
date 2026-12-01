"""Technical indicators used by Setup 1 (pure functions)."""

from __future__ import annotations

from app.modules.strategy.types import Candle


def ema(values: list[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError("period must be > 0")
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    k = 2 / (period + 1)
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    prev = seed
    for i in range(period, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def atr(candles: list[Candle], period: int) -> list[float | None]:
    if len(candles) < 2:
        return [None] * len(candles)
    trs: list[float] = [candles[0].high - candles[0].low]
    for i in range(1, len(candles)):
        c, p = candles[i], candles[i - 1]
        tr = max(c.high - c.low, abs(c.high - p.close), abs(c.low - p.close))
        trs.append(tr)
    return ema(trs, period)


def adx(candles: list[Candle], period: int) -> list[float | None]:
    """Wilder-style ADX approximation suitable for regime filters."""
    n = len(candles)
    out: list[float | None] = [None] * n
    if n < period + 2:
        return out
    plus_dm: list[float] = [0.0]
    minus_dm: list[float] = [0.0]
    tr: list[float] = [candles[0].high - candles[0].low]
    for i in range(1, n):
        up = candles[i].high - candles[i - 1].high
        down = candles[i - 1].low - candles[i].low
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
        c, p = candles[i], candles[i - 1]
        tr.append(max(c.high - c.low, abs(c.high - p.close), abs(c.low - p.close)))

    def wilder(series: list[float], p: int) -> list[float | None]:
        res: list[float | None] = [None] * len(series)
        if len(series) < p:
            return res
        s = sum(series[:p])
        res[p - 1] = s
        for i in range(p, len(series)):
            s = s - (s / p) + series[i]
            res[i] = s
        return res

    atr_w = wilder(tr, period)
    pdm_w = wilder(plus_dm, period)
    mdm_w = wilder(minus_dm, period)
    dx: list[float | None] = [None] * n
    for i in range(n):
        if atr_w[i] in (None, 0) or pdm_w[i] is None or mdm_w[i] is None:
            continue
        plus_di = 100 * (pdm_w[i] / atr_w[i])  # type: ignore[operator]
        minus_di = 100 * (mdm_w[i] / atr_w[i])  # type: ignore[operator]
        denom = plus_di + minus_di
        dx[i] = 0.0 if denom == 0 else abs(plus_di - minus_di) / denom * 100

    # Smooth DX into ADX
    vals = [d if d is not None else 0.0 for d in dx]
    start = next((i for i, d in enumerate(dx) if d is not None), None)
    if start is None or start + period > n:
        return out
    seed = sum(v for v in vals[start : start + period]) / period
    out[start + period - 1] = seed
    prev = seed
    for i in range(start + period, n):
        if dx[i] is None:
            continue
        prev = (prev * (period - 1) + dx[i]) / period  # type: ignore[operator]
        out[i] = prev
    return out


def vwap(candles: list[Candle]) -> list[float | None]:
    out: list[float | None] = []
    pv = 0.0
    vol = 0.0
    for c in candles:
        typical = (c.high + c.low + c.close) / 3
        pv += typical * c.volume
        vol += c.volume
        out.append(None if vol == 0 else pv / vol)
    return out


def last_completed(candles: list[Candle]) -> list[Candle]:
    return [c for c in candles if c.completed]
