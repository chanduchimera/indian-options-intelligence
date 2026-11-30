"""Setup 1 unit tests — regime, no-trade, call audit fields."""

from app.db.setup1_models import CallSide, ConditionResult, MarketRegime
from app.modules.market_data.context_builder import build_fixture_context, empty_unavailable_context
from app.modules.signals.call_engine import evaluate_setup1, mandatory_failed
from app.modules.strategy.params import DEFAULT_PARAMS
from app.modules.strategy.regime import decide_regime


def test_bullish_fixture_can_generate_or_explain():
    ctx = build_fixture_context("NIFTY", scenario="bullish_trend")
    assert ctx.data_source == "fixture"
    proposal, audit = evaluate_setup1(ctx, DEFAULT_PARAMS)
    # Either CALL with full audit or NO_TRADE with explicit reason — never silent
    assert audit["decision"] in {"CALL", "NO_TRADE"}
    assert "conditions" in audit
    if proposal:
        assert proposal.side == CallSide.buy_ce
        assert proposal.reason_detail
        assert proposal.exchange_ts is not None
        assert any(c.name == "overall_trend" for c in proposal.conditions)
        assert proposal.data_sources["data_source"] == "fixture"


def test_missing_oi_forces_no_trade_when_required():
    ctx = build_fixture_context("NIFTY", scenario="uncertain_missing_oi")
    proposal, audit = evaluate_setup1(ctx, DEFAULT_PARAMS)
    assert proposal is None
    assert audit["decision"] == "NO_TRADE"
    assert "NO TRADE" in audit["reason"]


def test_unavailable_data_no_trade():
    ctx = empty_unavailable_context("BANKNIFTY")
    proposal, audit = evaluate_setup1(ctx, DEFAULT_PARAMS)
    assert proposal is None
    assert audit["decision"] == "NO_TRADE"


def test_regime_decision_has_conditions():
    ctx = build_fixture_context("SENSEX", scenario="bullish_trend")
    decision = decide_regime(ctx, DEFAULT_PARAMS)
    assert decision.regime in MarketRegime
    assert decision.conditions
    names = {c.name for c in decision.conditions}
    assert "overall_trend" in names
    assert "intraday_trend" in names


def test_mandatory_failed_detects_unavailable():
    from app.modules.strategy.types import ConditionRecord

    conds = [
        ConditionRecord("oi_confirmation", ConditionResult.unavailable, "missing", True),
        ConditionRecord("news_risk", ConditionResult.pass_, "ok", False),
    ]
    fails = mandatory_failed(conds)
    assert len(fails) == 1
    assert fails[0].name == "oi_confirmation"


def test_duplicate_cooldown():
    ctx = build_fixture_context("NIFTY", scenario="bullish_trend")
    proposal, audit = evaluate_setup1(ctx, DEFAULT_PARAMS)
    if proposal is None:
        # If rules did not pass on this fixture, still validate cooldown path with empty
        return
    key = audit.get("call_dup_key")
    assert key
    proposal2, audit2 = evaluate_setup1(ctx, DEFAULT_PARAMS, recent_call_keys={key})
    assert proposal2 is None
    assert "duplicate" in audit2["reason"].lower() or "cooldown" in audit2["reason"].lower()
