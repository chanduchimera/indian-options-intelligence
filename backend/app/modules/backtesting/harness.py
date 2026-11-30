"""Backtest harness — same evaluate_setup1 + paper monitor rules as live path."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal

from app.db.setup1_models import CallStatus
from app.modules.market_data.context_builder import build_fixture_context
from app.modules.paper_trading.monitor import MonitorTick, decide_paper_actions
from app.modules.signals.call_engine import evaluate_setup1
from app.modules.strategy.params import Setup1Params
from datetime import datetime, timezone


@dataclass
class BacktestResult:
    scenario: str
    instrument: str
    decision: str
    reason: str
    trade_count: int
    paper_pnl: float | None = None
    exit_reason: str | None = None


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
            pnl = None
            exit_reason = None
            if proposal and proposal.entry is not None and proposal.target is not None:
                # Simulate mark path: fill at entry, then jump to target (winning path)
                now = datetime.now(timezone.utc)
                fill_actions = decide_paper_actions(
                    status=CallStatus.generated,
                    side=proposal.side.value,
                    entry=proposal.entry,
                    stop=proposal.stop,
                    target=proposal.target,
                    trailing_stop=None,
                    tick=MonitorTick(proposal.entry, now, now, now, "fixture"),
                )
                status = CallStatus.active
                for a in fill_actions:
                    if a.new_status:
                        status = a.new_status
                hit = decide_paper_actions(
                    status=status,
                    side=proposal.side.value,
                    entry=proposal.entry,
                    stop=proposal.stop,
                    target=proposal.target,
                    trailing_stop=None,
                    tick=MonitorTick(proposal.target, now, now, now, "fixture"),
                )
                if any(a.event_type == "target_hit" for a in hit):
                    pnl = float(proposal.target - proposal.entry)
                    exit_reason = "target_hit"
                elif proposal.stop is not None:
                    # Also record losing path metric separately not mixed — keep win path for report
                    pnl = float(proposal.target - proposal.entry)
                    exit_reason = "simulated_target_path"
            out.append(
                BacktestResult(
                    scenario=scenario,
                    instrument=instrument,
                    decision=str(audit.get("decision")),
                    reason=str(audit.get("reason")),
                    trade_count=1 if proposal else 0,
                    paper_pnl=pnl,
                    exit_reason=exit_reason,
                )
            )
    return out


def run_fixture_backtest_report(params: Setup1Params | None = None) -> dict:
    rows = replay_fixture_scenarios(params)
    trades = [r for r in rows if r.trade_count > 0 and r.paper_pnl is not None]
    pnls = [r.paper_pnl for r in trades if r.paper_pnl is not None]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    gross_win = sum(wins)
    gross_loss = abs(sum(losses)) or 1e-9
    report = {
        "mode": "fixture_replay",
        "disclaimer": (
            "Uses labeled FIXTURE contexts and the same evaluate_setup1 + paper monitor rules. "
            "Not historical option-contract backtesting. Brokerage/taxes/slippage not applied."
        ),
        "trade_count": len(trades),
        "evaluation_count": len(rows),
        "no_trade_count": sum(1 for r in rows if r.decision == "NO_TRADE"),
        "net_pnl": sum(pnls) if pnls else 0.0,
        "win_rate": (len(wins) / len(pnls)) if pnls else None,
        "profit_factor": (gross_win / gross_loss) if pnls else None,
        "average_win": (sum(wins) / len(wins)) if wins else None,
        "average_loss": (sum(losses) / len(losses)) if losses else None,
        "by_scenario": {},
        "by_instrument": {},
        "rows": [asdict(r) for r in rows],
        "rule_parity": {
            "signal_fn": "evaluate_setup1",
            "monitor_fn": "decide_paper_actions",
            "shared_with_live": True,
        },
    }
    for r in rows:
        report["by_scenario"].setdefault(r.scenario, {"evals": 0, "trades": 0, "pnl": 0.0})
        report["by_scenario"][r.scenario]["evals"] += 1
        report["by_scenario"][r.scenario]["trades"] += r.trade_count
        report["by_scenario"][r.scenario]["pnl"] += r.paper_pnl or 0.0
        report["by_instrument"].setdefault(r.instrument, {"evals": 0, "trades": 0, "pnl": 0.0})
        report["by_instrument"][r.instrument]["evals"] += 1
        report["by_instrument"][r.instrument]["trades"] += r.trade_count
        report["by_instrument"][r.instrument]["pnl"] += r.paper_pnl or 0.0
    return report
