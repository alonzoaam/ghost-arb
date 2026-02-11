"""
Phantom Arb — Simulation Engine

Paper trading engine that generates realistic fake trades based on
each TraderProfile's parameters. Mirrors the real execution interface
so switching paper → live is just a config change.

TODO Phase 1: THIS IS THE MAIN BUILD TARGET
- [ ] Implement start/stop/tick loop
- [ ] Generate trades per profile based on trade_frequency + win_rate
- [ ] Track balances, P&L, equity curves per profile
- [ ] Broadcast trades via WebSocket callback
- [ ] Handle profile toggling (activate/deactivate mid-run)

The React dashboard prototype (see frontend/) has a working client-side
simulation — port that logic here so it runs server-side and persists.
"""

import asyncio
import random
import time
from dataclasses import dataclass, field
from typing import Callable, Awaitable

from ..profiles import TraderProfile, PROFILES


# Example prediction market events for paper trading
# TODO: Make these profile-specific (BTC events for btc-arb, etc.)
TRADE_EVENTS = [
    "BTC > $98k by EOD",
    "BTC > $100k by Friday",
    "Fed holds rates March",
    "ETH > $4k by March",
    "SOL > $200 this week",
    "Rain in NYC tomorrow",
    "Temp > 60°F in Chicago",
    "Lakers win tonight",
    "UFC main event goes distance",
    "Senate passes AI bill",
    "Gov shutdown before April",
    "ETH/BTC ratio > 0.04",
    "BTC daily vol > 3%",
    "NFL draft #1 pick QB",
    "Hurricane Cat3+ Gulf",
    "CPI > 3.0% next report",
]


@dataclass
class SimulatedTrade:
    id: str
    profile_id: str
    event: str
    buy_platform: str
    sell_platform: str
    buy_price: float
    sell_price: float
    size: float
    profit: float
    spread: float
    timestamp: float
    status: str  # "PROFIT" or "LOSS"


@dataclass
class ProfileState:
    """Runtime state for a single trader profile."""
    profile: TraderProfile
    total_pnl: float = 0.0
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    equity_curve: list[float] = field(default_factory=lambda: [0.0])


class SimulationEngine:
    """
    Generates paper trades and maintains portfolio state.
    
    Usage:
        engine = SimulationEngine(on_trade=broadcast_fn)
        await engine.start()
        # ... trades stream out via on_trade callback
        await engine.stop()
    """

    def __init__(
        self,
        starting_balance: float = 10000.0,
        on_trade: Callable[[dict], Awaitable[None]] | None = None,
    ):
        self.balance = starting_balance
        self.starting_balance = starting_balance
        self.on_trade = on_trade
        self.running = False
        self.profile_states: dict[str, ProfileState] = {}
        self.trade_counter = 0

        # Initialize all profiles as inactive
        for profile in PROFILES:
            self.profile_states[profile.id] = ProfileState(profile=profile)

    def activate_profile(self, profile_id: str):
        if profile_id in self.profile_states:
            self.profile_states[profile_id].profile.is_active = True

    def deactivate_profile(self, profile_id: str):
        if profile_id in self.profile_states:
            self.profile_states[profile_id].profile.is_active = False

    def _generate_trade(self, profile: TraderProfile) -> SimulatedTrade:
        """
        Generate a single simulated trade for a profile.

        Logic ported from frontend/src/prototype/ArbitragePortfolio.jsx
        """
        self.trade_counter += 1

        # Win/loss based on profile's historical win rate
        is_win = random.random() < profile.win_rate

        # Randomize spread around the average (50%-150% of avg)
        spread = profile.avg_spread * (0.5 + random.random())

        # Randomize trade size (60%-140% of avg)
        size = profile.avg_trade_size * (0.6 + random.random() * 0.8)

        # Calculate profit/loss
        if is_win:
            profit = size * spread * (0.3 + random.random() * 0.7)
        else:
            profit = -(size * spread * (0.2 + random.random() * 0.5))

        # Pick random event
        event = random.choice(TRADE_EVENTS)

        # Pick buy/sell platforms (must be different if multiple available)
        buy_platform = random.choice(profile.markets)
        sell_platform = random.choice(profile.markets)
        while sell_platform == buy_platform and len(profile.markets) > 1:
            sell_platform = random.choice(profile.markets)

        # Generate realistic-looking prices (0.30-0.70 range)
        buy_price = 0.3 + random.random() * 0.4
        if is_win:
            sell_price = buy_price + spread
        else:
            sell_price = buy_price - spread * 0.3

        # Clamp prices to valid range (0.01-0.99)
        buy_price = max(0.01, min(0.99, buy_price))
        sell_price = max(0.01, min(0.99, sell_price))

        return SimulatedTrade(
            id=f"{profile.id}-{self.trade_counter}-{int(time.time() * 1000)}",
            profile_id=profile.id,
            event=event,
            buy_platform=buy_platform,
            sell_platform=sell_platform,
            buy_price=round(buy_price, 2),
            sell_price=round(sell_price, 2),
            size=round(size, 2),
            profit=round(profit, 2),
            spread=round(spread * 100, 2),  # Convert to percentage
            timestamp=time.time(),
            status="PROFIT" if is_win else "LOSS",
        )

    async def start(self):
        """
        Start the simulation loop.

        Runs forever (until stop() called), ticking once per second.
        Each tick, for each active profile:
          - Roll dice: probability = trade_frequency / 60
          - If hit, generate a trade and broadcast it
        """
        self.running = True

        while self.running:
            # Process each profile
            for profile_id, state in self.profile_states.items():
                profile = state.profile

                # Skip inactive profiles
                if not profile.is_active:
                    continue

                # Roll dice: trade_frequency per hour → probability per second
                # e.g., 8 trades/hr = 8/60 ≈ 13.3% chance each tick
                trade_probability = profile.trade_frequency / 60
                if random.random() > trade_probability:
                    continue

                # Generate the trade
                trade = self._generate_trade(profile)

                # Update profile state
                state.total_pnl += trade.profit
                state.total_trades += 1
                if trade.profit >= 0:
                    state.wins += 1
                else:
                    state.losses += 1
                state.equity_curve.append(state.total_pnl)

                # Update portfolio balance
                self.balance += trade.profit

                # Broadcast to WebSocket clients
                if self.on_trade:
                    await self.on_trade(self._trade_to_dict(trade))

            # Wait 1 second before next tick
            await asyncio.sleep(1.0)

    def _trade_to_dict(self, trade: SimulatedTrade) -> dict:
        """Convert trade to dict for JSON serialization."""
        return {
            "id": trade.id,
            "profileId": trade.profile_id,
            "event": trade.event,
            "buyPlatform": trade.buy_platform,
            "sellPlatform": trade.sell_platform,
            "buyPrice": trade.buy_price,
            "sellPrice": trade.sell_price,
            "size": trade.size,
            "profit": trade.profit,
            "spread": trade.spread,
            "timestamp": trade.timestamp,
            "status": trade.status,
        }

    async def stop(self):
        self.running = False

    def get_portfolio_summary(self) -> dict:
        return {
            "balance": self.balance,
            "starting_balance": self.starting_balance,
            "total_pnl": self.balance - self.starting_balance,
            "pnl_percent": (self.balance - self.starting_balance) / self.starting_balance * 100,
            "profiles": {
                pid: {
                    "pnl": state.total_pnl,
                    "trades": state.total_trades,
                    "win_rate": (state.wins / state.total_trades * 100) if state.total_trades > 0 else 0,
                    "active": state.profile.is_active,
                }
                for pid, state in self.profile_states.items()
            },
        }
