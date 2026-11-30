"""Paper market pack APIs — OI / India VIX / scenario for Setup 1 call generation."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.deps import CurrentUser
from app.modules.market_data.market_pack import (
    ensure_seeded,
    get_pack,
    list_packs,
    update_pack,
)

router = APIRouter(prefix="/market-pack", tags=["market-pack"])


class PackPatch(BaseModel):
    last_price: float | None = Field(default=None, gt=0)
    call_oi: float | None = Field(default=None, gt=0)
    put_oi: float | None = Field(default=None, gt=0)
    pcr: float | None = Field(default=None, gt=0)
    vix: float | None = Field(default=None, gt=0, lt=100)
    vix_pct_change: float | None = None
    vix_regime: str | None = None
    option_chain_available: bool | None = None
    scenario: str | None = Field(default=None, description="bullish_trend|bearish_trend|sideways")
    note: str | None = None


@router.get("")
async def get_all_packs(user: CurrentUser) -> dict:
    _ = user
    ensure_seeded()
    return {
        "packs": list_packs(),
        "label": "paper_market_pack",
        "notes": [
            "OI and India VIX here power Setup 1 call generation until a licensed broker feed is connected.",
            "Not exchange-licensed live chain data.",
        ],
    }


@router.get("/{instrument}")
async def get_one(instrument: str, user: CurrentUser) -> dict:
    _ = user
    return {"pack": get_pack(instrument).__dict__}


@router.patch("/{instrument}")
async def patch_one(instrument: str, body: PackPatch, user: CurrentUser) -> dict:
    _ = user
    if body.scenario and body.scenario not in {"bullish_trend", "bearish_trend", "sideways"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid scenario")
    pack = update_pack(instrument, body.model_dump(exclude_none=True))
    return {"ok": True, "pack": pack.__dict__}
