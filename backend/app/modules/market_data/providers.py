"""
Provider-independent market data interfaces (Milestone 1 — stubs only).

Do NOT invent broker-specific HTTP endpoints here. Concrete adapters in later
milestones will implement these Protocols using each broker's official SDK/docs.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class MarketDataProvider(Protocol):
    """Live or delayed quotes / LTP for index underlyings and options."""

    provider_id: str

    async def get_quote(self, instrument_token: str) -> dict[str, Any]:
        """Return a normalized quote dict for one instrument."""
        ...

    async def get_quotes(self, instrument_tokens: list[str]) -> list[dict[str, Any]]:
        """Batch quotes."""
        ...


@runtime_checkable
class OptionChainProvider(Protocol):
    """Option chain snapshots for an underlying + expiry."""

    provider_id: str

    async def get_option_chain(
        self,
        underlying: str,
        expiry: datetime,
    ) -> dict[str, Any]:
        """Normalized chain: strikes, CE/PE OI, IV, LTP, etc."""
        ...


@runtime_checkable
class HistoricalDataProvider(Protocol):
    """OHLCV / tick history for backtesting and charts."""

    provider_id: str

    async def get_candles(
        self,
        instrument_token: str,
        interval: str,
        start: datetime,
        end: datetime,
    ) -> list[dict[str, Any]]:
        ...


@runtime_checkable
class InstrumentMasterProvider(Protocol):
    """Tradable instrument universe sync."""

    provider_id: str

    async def list_instruments(self, underlying: str | None = None) -> list[dict[str, Any]]:
        ...

    async def resolve(self, symbol: str, exchange: str) -> dict[str, Any] | None:
        ...


class MockMarketDataProvider:
    """[MOCK PLACEHOLDER] — labeled mock for local UI wiring only."""

    provider_id = "mock"

    async def get_quote(self, instrument_token: str) -> dict[str, Any]:
        return {
            "provider": self.provider_id,
            "instrument_token": instrument_token,
            "ltp": None,
            "status": "mock_placeholder",
            "note": "No live broker connected (Milestone 1).",
        }

    async def get_quotes(self, instrument_tokens: list[str]) -> list[dict[str, Any]]:
        return [await self.get_quote(t) for t in instrument_tokens]


class MockOptionChainProvider:
    """[MOCK PLACEHOLDER]"""

    provider_id = "mock"

    async def get_option_chain(self, underlying: str, expiry: datetime) -> dict[str, Any]:
        return {
            "provider": self.provider_id,
            "underlying": underlying,
            "expiry": expiry.isoformat(),
            "strikes": [],
            "status": "mock_placeholder",
        }


class MockHistoricalDataProvider:
    """[MOCK PLACEHOLDER]"""

    provider_id = "mock"

    async def get_candles(
        self,
        instrument_token: str,
        interval: str,
        start: datetime,
        end: datetime,
    ) -> list[dict[str, Any]]:
        return []


class MockInstrumentMasterProvider:
    """[MOCK PLACEHOLDER] — static index labels only."""

    provider_id = "mock"

    async def list_instruments(self, underlying: str | None = None) -> list[dict[str, Any]]:
        items = [
            {"symbol": "NIFTY", "exchange": "NSE", "type": "INDEX"},
            {"symbol": "BANKNIFTY", "exchange": "NSE", "type": "INDEX"},
            {"symbol": "SENSEX", "exchange": "BSE", "type": "INDEX"},
        ]
        if underlying:
            return [i for i in items if i["symbol"] == underlying.upper()]
        return items

    async def resolve(self, symbol: str, exchange: str) -> dict[str, Any] | None:
        for item in await self.list_instruments():
            if item["symbol"] == symbol.upper() and item["exchange"] == exchange.upper():
                return item
        return None


def get_default_providers() -> dict[str, Any]:
    """Factory used by future DI; returns mocks in Milestone 1."""
    return {
        "market_data": MockMarketDataProvider(),
        "option_chain": MockOptionChainProvider(),
        "historical": MockHistoricalDataProvider(),
        "instruments": MockInstrumentMasterProvider(),
    }
