"""TradingView temporary intake APIs (manual snapshot + webhook)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.deps import CurrentUser
from app.modules.market_data.tradingview_store import (
    SYMBOL_MAP,
    list_snapshots,
    parse_tradingview_payload,
    save_snapshot,
)

router = APIRouter(prefix="/tradingview", tags=["tradingview"])


class SnapshotIn(BaseModel):
    instrument: str = Field(..., description="NIFTY | BANKNIFTY | SENSEX or NSE:NIFTY")
    symbol: str | None = None
    last_price: float = Field(..., gt=0)
    exchange_ts: str | None = None
    provider_ts: str | None = None
    interval: str | None = None
    note: str | None = "manual_from_tradingview_chart"


@router.get("/symbols")
async def symbols() -> dict:
    return {
        "symbols": SYMBOL_MAP,
        "mode": "temporary_check",
        "notes": [
            "Use official TradingView widgets in the UI for visual checks.",
            "POST snapshots manually or via TradingView alert webhooks.",
            "TradingView cloud webhooks only allow ports 80/443 — use a public HTTPS URL or tunnel for alerts.",
            "Do not scrape TradingView.",
        ],
    }


@router.get("/snapshots")
async def snapshots(user: CurrentUser) -> dict:
    _ = user
    return {"snapshots": list_snapshots()}


@router.post("/snapshots")
async def create_snapshot(body: SnapshotIn, user: CurrentUser) -> dict:
    _ = user
    snap = parse_tradingview_payload(body.model_dump(exclude_none=True))
    save_snapshot(snap)
    return {"ok": True, "snapshot": snap.to_dict()}


@router.post("/webhook")
async def tradingview_webhook(
    request: Request,
    x_ioi_token: str | None = Header(default=None),
) -> dict:
    """
    Public-ish webhook for TradingView alerts.
    If TRADINGVIEW_WEBHOOK_TOKEN is set, require header X-IOI-Token.
    """
    settings = get_settings()
    if settings.tradingview_webhook_token:
        if not x_ioi_token or x_ioi_token != settings.tradingview_webhook_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook token")

    content_type = request.headers.get("content-type", "")
    try:
        if "application/json" in content_type:
            payload: Any = await request.json()
        else:
            text = (await request.body()).decode("utf-8")
            payload = text
        snap = parse_tradingview_payload(payload)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    save_snapshot(snap)
    return {"ok": True, "instrument": snap.instrument, "last_price": snap.last_price}
