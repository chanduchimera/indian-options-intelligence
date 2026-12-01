"""Versioned Setup 1 strategy parameters (configurable, no hard-coded magic in engines)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


STRATEGY_ID = "setup1_regime_options"
STRATEGY_VERSION = "1.0.0"
STRATEGY_NAME = "Market Regime Intelligence — Options Calls"


@dataclass
class Setup1Params:
    # Trend
    ema_fast: int = 9
    ema_slow: int = 21
    adx_period: int = 14
    adx_trend_min: float = 20.0
    adx_strong: float = 30.0
    atr_period: int = 14
    htf_timeframes: list[str] = field(default_factory=lambda: ["1D", "60m"])
    itf_timeframes: list[str] = field(default_factory=lambda: ["15m", "5m"])
    ltf_timeframes: list[str] = field(default_factory=lambda: ["5m", "3m"])
    require_htf_ltf_align: bool = True

    # Regime hysteresis
    regime_min_dwell_bars: int = 3

    # Zones
    zone_lookback: int = 50
    zone_min_strength: float = 0.4

    # OI / VIX
    oi_required_for_buy: bool = True
    oi_required_for_sell: bool = True
    vix_required: bool = True
    vix_max_for_buy: float = 25.0
    vix_max_for_sell: float = 22.0
    max_data_age_seconds: int = 120

    # Price action
    confirm_on_closed_candle: bool = True
    min_risk_reward: float = 1.5

    # Calls
    min_quality_threshold: float = 0.65  # uncalibrated score — UI must not claim certainty
    quality_is_calibrated: bool = False
    cooldown_minutes: int = 30
    duplicate_strike_window_minutes: int = 60
    default_lot_size: int = 25  # placeholder default; prefer instrument master when present

    # Expiry day
    expiry_stricter_quality: float = 0.75
    expiry_size_factor: float = 0.5
    expiry_block_new_after_minutes_to_close: int = 60

    # Sideways sell
    allow_credit_spreads: bool = True
    min_credit_pct_of_width: float = 0.25

    instruments: list[str] = field(default_factory=lambda: ["NIFTY", "BANKNIFTY", "SENSEX"])

    def to_json_dict(self) -> dict[str, Any]:
        return asdict(self)


DEFAULT_PARAMS = Setup1Params()
