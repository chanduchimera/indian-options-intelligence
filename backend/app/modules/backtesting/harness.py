"""Backtest harness — reuses Setup 1 evaluate_setup1 rules (parity with live path)."""

from __future__ import annotations

from dataclasses import dataclass

from app.modules.market_data.context_builder import build_fixture_context
from app.modules.signals.call_engine import evaluate_setup1
from app.modules.strategy.params import Setup1Params


@dataclass
class BacktestResult:
    scenario: str
    instrument: str
    decision: str
    reason: str
    trade_count: int


def replay_fixture_scenarios(params: Setup1Params | None = None) -> list[BacktestResult]:
    """
    Fixture replay only — not a substitute for historical option-contract backtests.
    Uses the same evaluate_setup1 function as live evaluation.
    """
    params = params or Setup1Params()
    out: list[BacktestResult] = []
    for instrument in params.instruments:
        for scenario in ("bullish_trend", "bearish_trend", "sideways", "uncertain_missing_oi"):
            ctx = build_fixture_context(instrument, scenario=scenario)  # type: ignore[arg-type]
            proposal, audit = evaluate_setup1(ctx, params)
            out.append(
                BacktestResult(
                    scenario=scenario,
                    instrument=instrument,
                    decision=str(audit.get("decision")),
                    reason=str(audit.get("reason")),
                    trade_count=1 if proposal else 0,
                )
            )
    return out
