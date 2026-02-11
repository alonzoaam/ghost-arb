"""
Phantom Arb — Base Market Client

Abstract base class that all market integrations must implement.
This ensures the SimulationEngine and real ExecutionEngine have
identical interfaces — paper → live switching is just a swap.

TODO Phase 2: Implement KalshiClient(BaseMarketClient)
TODO Phase 2: Implement PolymarketClient(BaseMarketClient)
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class MarketContract:
    """A single contract (YES/NO outcome) on a prediction market."""
    market_id: str
    event_title: str
    platform: str
    yes_price: float
    no_price: float
    volume: float
    last_updated: float  # unix timestamp


@dataclass
class OrderResult:
    """Result of placing an order."""
    success: bool
    order_id: str | None
    fill_price: float | None
    error: str | None = None


class BaseMarketClient(ABC):
    """Interface that all market clients must implement."""

    @abstractmethod
    async def get_markets(self) -> list[MarketContract]:
        """Fetch all available markets/contracts."""
        ...

    @abstractmethod
    async def get_market(self, market_id: str) -> MarketContract | None:
        """Fetch a specific market by ID."""
        ...

    @abstractmethod
    async def place_order(
        self, market_id: str, side: str, price: float, size: float
    ) -> OrderResult:
        """Place an order. side = 'yes' or 'no'."""
        ...

    @abstractmethod
    async def get_positions(self) -> list[dict]:
        """Get current open positions."""
        ...

    @abstractmethod
    async def get_balance(self) -> float:
        """Get available account balance."""
        ...
