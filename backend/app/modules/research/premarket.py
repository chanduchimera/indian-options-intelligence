"""Pre-open gap and overnight context (does not assume gap continuation)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.modules.research.previous_session import PreviousSessionReport

GapDirection = Literal["up", "down", "flat", "unknown"]
Alignment = Literal["aligned_bullish", "aligned_bearish", "mixed", "unknown"]


@dataclass
class PremarketReport:
    gap_pct: float | None
    gap_points: float | None
    gap_direction: GapDirection
    gap_vs_prev_range: float | None
    gift_nifty_direction: GapDirection
    global_alignment: Alignment
    expected_volatility: Literal["low", "normal", "elevated", "event", "unknown"]
    scheduled_events: list[str] = field(default_factory=list)
    overnight_notes: list[str] = field(default_factory=list)
    data_freshness: dict[str, Any] = field(default_factory=dict)
    continuation_assumed: bool = False  # always False by policy

    def as_dict(self) -> dict[str, Any]:
        return {
            "gap_pct": self.gap_pct,
            "gap_points": self.gap_points,
            "gap_direction": self.gap_direction,
            "gap_vs_prev_range": self.gap_vs_prev_range,
            "gift_nifty_direction": self.gift_nifty_direction,
            "global_alignment": self.global_alignment,
            "expected_volatility": self.expected_volatility,
            "scheduled_events": self.scheduled_events,
            "overnight_notes": self.overnight_notes,
            "data_freshness": self.data_freshness,
            "continuation_assumed": self.continuation_assumed,
            "policy": "Do not assume pre-open direction continues after the open.",
        }


def _dir_from_change(change_pct: float | None, flat_eps: float = 0.05) -> GapDirection:
    if change_pct is None:
        return "unknown"
    if change_pct > flat_eps:
        return "up"
    if change_pct < -flat_eps:
        return "down"
    return "flat"


def analyze_premarket(
    previous: PreviousSessionReport,
    *,
    reference_open_or_preopen: float | None,
    gift_nifty_change_pct: float | None = None,
    us_change_pct: float | None = None,
    asia_change_pct: float | None = None,
    india_vix: float | None = None,
    india_vix_change_pct: float | None = None,
    scheduled_events: list[str] | None = None,
    news_risk: bool = False,
    sources_available: dict[str, bool] | None = None,
) -> PremarketReport:
    gap_points = None
    gap_pct = None
    gap_vs = None
    gap_dir: GapDirection = "unknown"
    notes: list[str] = []

    if reference_open_or_preopen is not None and previous.close:
        gap_points = reference_open_or_preopen - previous.close
        gap_pct = (gap_points / previous.close) * 100.0
        gap_dir = _dir_from_change(gap_pct)
        if previous.range > 0:
            gap_vs = abs(gap_points) / previous.range
            if gap_vs >= 0.5:
                notes.append("Gap is large relative to previous-day range (>=50%).")

    gift_dir = _dir_from_change(gift_nifty_change_pct)
    us_dir = _dir_from_change(us_change_pct)
    asia_dir = _dir_from_change(asia_change_pct)

    dirs = [d for d in (gift_dir, us_dir, asia_dir) if d in {"up", "down"}]
    if not dirs:
        alignment: Alignment = "unknown"
    elif all(d == "up" for d in dirs):
        alignment = "aligned_bullish"
    elif all(d == "down" for d in dirs):
        alignment = "aligned_bearish"
    else:
        alignment = "mixed"

    events = list(scheduled_events or [])
    vol: Literal["low", "normal", "elevated", "event", "unknown"] = "unknown"
    if events or news_risk:
        vol = "event"
        notes.append("Scheduled event or news risk flagged — prefer WAIT until price confirms.")
    elif india_vix is not None:
        if india_vix >= 20 or (india_vix_change_pct is not None and india_vix_change_pct >= 8):
            vol = "elevated"
        elif india_vix <= 12:
            vol = "low"
        else:
            vol = "normal"

    if gap_dir != "unknown" and gift_dir not in {"unknown", "flat"} and gap_dir != gift_dir:
        notes.append("Gap direction disagrees with GIFT Nifty — do not fade or chase without PA confirmation.")

    return PremarketReport(
        gap_pct=gap_pct,
        gap_points=gap_points,
        gap_direction=gap_dir,
        gap_vs_prev_range=gap_vs,
        gift_nifty_direction=gift_dir,
        global_alignment=alignment,
        expected_volatility=vol,
        scheduled_events=events,
        overnight_notes=notes,
        data_freshness=sources_available or {},
        continuation_assumed=False,
    )
