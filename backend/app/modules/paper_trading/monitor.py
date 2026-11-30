"""Paper-trading monitor — append-only call events; never overwrite original reason."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from app.db.setup1_models import CallStatus


@dataclass
class MonitorTick:
    """Mark-to-market input. Prefer exchange/provider timestamps over server time."""

    premium: Decimal
    exchange_ts: datetime | None
    provider_ts: datetime | None
    received_ts: datetime
    source: str


@dataclass
class MonitorAction:
    event_type: str
    new_status: CallStatus | None
    field_updates: dict
    reason: str
    rule_id: str


def _dec(v: Decimal | float | int | None) -> Decimal | None:
    if v is None:
        return None
    return v if isinstance(v, Decimal) else Decimal(str(v))


def decide_paper_actions(
    *,
    status: CallStatus,
    side: str,
    entry: Decimal | None,
    stop: Decimal | None,
    target: Decimal | None,
    trailing_stop: Decimal | None,
    tick: MonitorTick,
    entry_pending: bool = False,
) -> list[MonitorAction]:
    """
    Pure rules for paper lifecycle.
    BUY CE/PE: premium rising favors target; stop if premium <= stop.
    Credit spreads: simplified — treat `entry` as credit received; stop/target on mark.
    """
    actions: list[MonitorAction] = []
    px = tick.premium
    now = tick.received_ts if tick.received_ts.tzinfo else tick.received_ts.replace(tzinfo=timezone.utc)

    # Fill when generated / entry_pending and price reaches entry band
    if status in {CallStatus.generated, CallStatus.entry_pending} and entry is not None:
        # Fill if premium is within 10% of entry or better for buys
        if side in {"buy_ce", "buy_pe"}:
            if px <= entry * Decimal("1.10"):
                actions.append(
                    MonitorAction(
                        event_type="paper_fill",
                        new_status=CallStatus.active,
                        field_updates={
                            "status": CallStatus.active.value,
                            "paper_fill_ts": now.isoformat(),
                            "entry_trigger_ts": (tick.exchange_ts or now).isoformat(),
                            "entry_price": str(px),
                        },
                        reason=f"Paper fill at premium {px} (entry ref {entry})",
                        rule_id="paper_fill_buy",
                    )
                )
                status = CallStatus.active
                entry = px
        elif side == "credit_spread":
            actions.append(
                MonitorAction(
                    event_type="paper_fill",
                    new_status=CallStatus.active,
                    field_updates={
                        "status": CallStatus.active.value,
                        "paper_fill_ts": now.isoformat(),
                        "entry_trigger_ts": (tick.exchange_ts or now).isoformat(),
                    },
                    reason=f"Paper credit-spread fill marked at {px}",
                    rule_id="paper_fill_credit",
                )
            )
            status = CallStatus.active

    if status != CallStatus.active:
        return actions

    stop_lvl = _dec(trailing_stop) if trailing_stop is not None else stop
    # Target / stop for long premium
    if side in {"buy_ce", "buy_pe"}:
        if target is not None and px >= target:
            actions.append(
                MonitorAction(
                    event_type="target_hit",
                    new_status=CallStatus.target_hit,
                    field_updates={
                        "status": CallStatus.target_hit.value,
                        "exit_ts": now.isoformat(),
                        "last_updated_at": now.isoformat(),
                    },
                    reason=f"Target reached: premium {px} >= target {target}",
                    rule_id="paper_target_buy",
                )
            )
            return actions
        if stop_lvl is not None and px <= stop_lvl:
            actions.append(
                MonitorAction(
                    event_type="stop_hit",
                    new_status=CallStatus.stop_hit,
                    field_updates={
                        "status": CallStatus.stop_hit.value,
                        "exit_ts": now.isoformat(),
                        "last_updated_at": now.isoformat(),
                    },
                    reason=f"Stop reached: premium {px} <= stop {stop_lvl}",
                    rule_id="paper_stop_buy",
                )
            )
            return actions
        # Trailing stop: ratchet up when premium advances 20% from entry
        if entry is not None and px >= entry * Decimal("1.20"):
            new_trail = (px * Decimal("0.90")).quantize(Decimal("0.05"))
            if trailing_stop is None or new_trail > trailing_stop:
                actions.append(
                    MonitorAction(
                        event_type="trailing_stop_update",
                        new_status=None,
                        field_updates={
                            "trailing_stop": str(new_trail),
                            "last_updated_at": now.isoformat(),
                        },
                        reason=f"Trailing stop raised to {new_trail} (premium {px})",
                        rule_id="paper_trail_buy",
                    )
                )
        # Approaching alerts (warning only — no status change)
        if target is not None and px >= target * Decimal("0.90") and px < target:
            actions.append(
                MonitorAction(
                    event_type="target_approaching",
                    new_status=None,
                    field_updates={},
                    reason=f"Premium {px} within 10% of target {target}",
                    rule_id="alert_target_near",
                )
            )
        if stop_lvl is not None and px <= stop_lvl * Decimal("1.10") and px > stop_lvl:
            actions.append(
                MonitorAction(
                    event_type="stop_approaching",
                    new_status=None,
                    field_updates={},
                    reason=f"Premium {px} within 10% of stop {stop_lvl}",
                    rule_id="alert_stop_near",
                )
            )

    elif side == "credit_spread":
        # Simplified: stop if mark worsens beyond 2x credit; target if decays to 50% credit
        if entry is not None:
            if px >= entry * Decimal("2"):
                actions.append(
                    MonitorAction(
                        event_type="stop_hit",
                        new_status=CallStatus.stop_hit,
                        field_updates={
                            "status": CallStatus.stop_hit.value,
                            "exit_ts": now.isoformat(),
                            "last_updated_at": now.isoformat(),
                        },
                        reason=f"Credit spread stop: mark {px} >= 2x credit {entry}",
                        rule_id="paper_stop_credit",
                    )
                )
            elif px <= entry * Decimal("0.5"):
                actions.append(
                    MonitorAction(
                        event_type="target_hit",
                        new_status=CallStatus.target_hit,
                        field_updates={
                            "status": CallStatus.target_hit.value,
                            "exit_ts": now.isoformat(),
                            "last_updated_at": now.isoformat(),
                        },
                        reason=f"Credit spread target: mark {px} <= 50% of credit {entry}",
                        rule_id="paper_target_credit",
                    )
                )

    return actions


def apply_manual_exit(
    *,
    premium: Decimal,
    reason: str,
    when: datetime | None = None,
) -> MonitorAction:
    now = when or datetime.now(timezone.utc)
    return MonitorAction(
        event_type="manual_exit",
        new_status=CallStatus.exited,
        field_updates={
            "status": CallStatus.exited.value,
            "exit_ts": now.isoformat(),
            "last_updated_at": now.isoformat(),
        },
        reason=reason or f"Manual paper exit at {premium}",
        rule_id="paper_manual_exit",
    )
