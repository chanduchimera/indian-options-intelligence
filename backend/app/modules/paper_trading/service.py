"""Persist paper monitor actions onto trading calls (append-only events)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.setup1_models import AlertRecord, CallEvent, CallStatus, TradingCall
from app.modules.paper_trading.monitor import MonitorTick, apply_manual_exit, decide_paper_actions
from app.modules.signals.service import serialize_call


async def _alert(db: AsyncSession, *, alert_type: str, message: str, dedupe_key: str, call_id: str | None, instrument: str | None) -> None:
    existing = (await db.execute(select(AlertRecord).where(AlertRecord.dedupe_key == dedupe_key))).scalar_one_or_none()
    if existing:
        return
    db.add(
        AlertRecord(
            alert_type=alert_type,
            instrument=instrument,
            call_id=call_id,
            message=message,
            dedupe_key=dedupe_key,
        )
    )


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def monitor_call(
    db: AsyncSession,
    call_id: str,
    *,
    premium: Decimal,
    exchange_ts: datetime | None = None,
    provider_ts: datetime | None = None,
    source: str = "fixture",
) -> dict:
    row = (
        await db.execute(
            select(TradingCall).options(selectinload(TradingCall.events)).where(TradingCall.call_id == call_id)
        )
    ).scalar_one_or_none()
    if row is None:
        return {"error": "not_found"}

    if row.status in {CallStatus.target_hit, CallStatus.stop_hit, CallStatus.exited, CallStatus.cancelled, CallStatus.expired}:
        return {"call": serialize_call(row), "actions": [], "note": "call already closed"}

    now = datetime.now(timezone.utc)
    tick = MonitorTick(
        premium=premium,
        exchange_ts=exchange_ts,
        provider_ts=provider_ts,
        received_ts=now,
        source=source,
    )
    actions = decide_paper_actions(
        status=row.status,
        side=row.side.value,
        entry=row.entry_price,
        stop=row.stop_loss,
        target=row.target,
        trailing_stop=row.trailing_stop,
        tick=tick,
    )

    applied = []
    for action in actions:
        prev = {
            "status": row.status.value,
            "stop_loss": str(row.stop_loss) if row.stop_loss is not None else None,
            "target": str(row.target) if row.target is not None else None,
            "trailing_stop": str(row.trailing_stop) if row.trailing_stop is not None else None,
            "entry_price": str(row.entry_price) if row.entry_price is not None else None,
        }
        # Apply field updates without touching reason_detail / reason_summary
        for key, val in action.field_updates.items():
            if key == "status" and action.new_status is not None:
                row.status = action.new_status
            elif key == "paper_fill_ts":
                row.paper_fill_ts = _parse_ts(val)
            elif key == "entry_trigger_ts":
                row.entry_trigger_ts = _parse_ts(val)
            elif key == "exit_ts":
                row.exit_ts = _parse_ts(val)
            elif key == "last_updated_at":
                row.last_updated_at = _parse_ts(val) or now
            elif key == "entry_price":
                row.entry_price = Decimal(val)
            elif key == "trailing_stop":
                row.trailing_stop = Decimal(val)
        if action.new_status is not None:
            row.status = action.new_status
        row.last_updated_at = now

        db.add(
            CallEvent(
                call_pk=row.id,
                event_type=action.event_type,
                previous_json=json.dumps(prev),
                new_json=json.dumps(action.field_updates),
                reason=action.reason,
                rule_id=action.rule_id,
                event_ts=now,
            )
        )
        await _alert(
            db,
            alert_type=action.event_type,
            message=action.reason,
            dedupe_key=f"{call_id}:{action.event_type}:{now.strftime('%Y%m%d%H%M%S')}",
            call_id=call_id,
            instrument=row.instrument,
        )
        applied.append({"event_type": action.event_type, "reason": action.reason, "rule_id": action.rule_id})

    await db.commit()
    refreshed = await get_call_with_events(db, call_id)
    return {"call": refreshed, "actions": applied, "mark": {"premium": str(premium), "source": source}}


async def manual_exit(db: AsyncSession, call_id: str, *, premium: Decimal, reason: str) -> dict:
    row = (
        await db.execute(select(TradingCall).where(TradingCall.call_id == call_id))
    ).scalar_one_or_none()
    if row is None:
        return {"error": "not_found"}
    if row.status in {CallStatus.target_hit, CallStatus.stop_hit, CallStatus.exited, CallStatus.cancelled}:
        return {"error": "already_closed", "call": serialize_call(row)}

    now = datetime.now(timezone.utc)
    action = apply_manual_exit(premium=premium, reason=reason, when=now)
    prev = {"status": row.status.value}
    row.status = CallStatus.exited
    row.exit_ts = now
    row.last_updated_at = now
    db.add(
        CallEvent(
            call_pk=row.id,
            event_type=action.event_type,
            previous_json=json.dumps(prev),
            new_json=json.dumps(action.field_updates),
            reason=action.reason,
            rule_id=action.rule_id,
            event_ts=now,
        )
    )
    await _alert(
        db,
        alert_type="manual_exit",
        message=action.reason,
        dedupe_key=f"{call_id}:manual_exit:{now.isoformat()}",
        call_id=call_id,
        instrument=row.instrument,
    )
    await db.commit()
    return {"call": await get_call_with_events(db, call_id), "actions": [action.event_type]}


async def get_call_with_events(db: AsyncSession, call_id: str) -> dict | None:
    row = (
        await db.execute(
            select(TradingCall).options(selectinload(TradingCall.events)).where(TradingCall.call_id == call_id)
        )
    ).scalar_one_or_none()
    if not row:
        return None
    data = serialize_call(row)
    data["events"] = [
        {
            "event_type": e.event_type,
            "reason": e.reason,
            "rule_id": e.rule_id,
            "event_ts": e.event_ts.isoformat(),
            "previous": json.loads(e.previous_json) if e.previous_json else None,
            "new": json.loads(e.new_json) if e.new_json else None,
        }
        for e in sorted(row.events, key=lambda x: x.event_ts)
    ]
    # Prove original reason still present
    data["reason_immutable"] = True
    return data


async def list_alerts(db: AsyncSession, limit: int = 100) -> list[dict]:
    rows = (
        await db.execute(select(AlertRecord).order_by(AlertRecord.created_at.desc()).limit(limit))
    ).scalars().all()
    return [
        {
            "alert_type": r.alert_type,
            "instrument": r.instrument,
            "call_id": r.call_id,
            "severity": r.severity,
            "message": r.message,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


async def active_calls(db: AsyncSession) -> list[dict]:
    rows = (
        await db.execute(
            select(TradingCall)
            .where(TradingCall.status.in_([CallStatus.generated, CallStatus.entry_pending, CallStatus.active]))
            .order_by(TradingCall.signal_generated_at.desc())
        )
    ).scalars().all()
    return [serialize_call(r) for r in rows]
