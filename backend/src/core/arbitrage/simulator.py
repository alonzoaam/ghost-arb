"""
Paper Trading Simulation Engine
================================
Generates realistic fake trades based on trader profile parameters.
Used to test the full system before connecting real market data.

This is the engine that powers the dashboard in paper mode.
It should produce statistically similar results to what we'd expect
from real arb trading (with some randomness).

TODO (Claude Code):
- Add market regime simulation (high vol = more opportunities)
- Correlate profiles (when BTC moves, crypto-vol should fire too)
- Add realistic time-of-day patterns (more trades during market hours)
- Track simulated order book impact
- Save trades to PostgreSQL for long-term analysis
"""

import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Optional

from backend.src.core.profiles import TraderProfile, get_active_profiles, PROFILES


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
    spread_pct: float
    timestamp: datetime
    is_win: bool


@dataclass
class ProfileState:
    """Running state for a single profile during simulation."""
    total_pnl: float = 0.0
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    daily_pnl: float = 0.0
    equity_curve: List[float] = field(default_factory=lambda: [0.0])
    trades: List[SimulatedTrade] = field(default_factory=list)
    is_halted: bool = False  # True if daily loss limit hit


# Sample events per profile type
SAMPLE_EVENTS = {
    "btc-arb": [
        "BTC > $98k by EOD", "BTC > $100k by Friday",
        "BTC > $95k tomorrow", "BTC daily close > $97k",
    ],
    "politics-arb": [
        "Senate passes AI bill", "Gov shutdown before April",
        "Fed chair reconfirmed", "Executive order on crypto",
    ],
    "weather-arb": [
        "Rain in NYC tomorrow", "Temp > 60°F in Chicago",
        "Hurricane Cat3+ Gulf", "Snow in Denver this week",
    ],
    "crypto-vol": [
        "ETH > $4k by March", "SOL > $200 this week",
        "ETH/BTC ratio > 0.04", "BTC daily vol > 3%",
    ],
    "sports-arb": [
        "Lakers win tonight", "UFC main event goes distance",
        "NFL draft #1 pick QB", "Super Bowl spread > 7",
    ],
    "fed-rates": [
        "Fed holds rates March", "CPI > 3.0% next report",
        "Rate cut by June", "Fed dot plot shows 2 cuts",
    ],
}


class SimulationEngine:
    """
    Runs paper trading simulation for all active profiles.
    Call tick() on a regular interval (e.g., every second).
    Each tick represents ~1 minute of simulated market time.
    """

    def __init__(self, starting_balance: float = 10000.0):
        self.balance = starting_balance
        self.starting_balance = starting_balance
        self.profile_states: Dict[str, ProfileState] = {}
        self.all_trades: List[SimulatedTrade] = []
        self.equity_curve: List[float] = [starting_balance]
        self.trade_counter = 0
        self.tick_count = 0

    def tick(self, active_profile_ids: List[str], speed: float = 1.0) -> List[SimulatedTrade]:
        """
        Simulate one time step. Returns any trades generated this tick.
        speed: multiplier for trade frequency (2.0 = 2x faster)
        """
        self.tick_count += 1
        new_trades = []

        for pid in active_profile_ids:
            profile = next((p for p in PROFILES if p.id == pid), None)
            if not profile:
                continue

            state = self.profile_states.setdefault(pid, ProfileState())
            if state.is_halted:
                continue

            # Probability of a trade this tick (scaled by speed)
            prob = (profile.trade_frequency / 60.0) * speed
            if random.random() > prob:
                continue

            trade = self._generate_trade(profile)
            new_trades.append(trade)

            # Update state
            state.total_pnl += trade.profit
            state.total_trades += 1
            state.daily_pnl += trade.profit
            if trade.is_win:
                state.wins += 1
            else:
                state.losses += 1
            state.equity_curve.append(state.total_pnl)
            state.trades.append(trade)

            # Check daily loss limit
            if state.daily_pnl < -profile.daily_loss_limit:
                state.is_halted = True

            # Update portfolio balance
            self.balance += trade.profit
            self.all_trades.insert(0, trade)

        # Keep lists bounded
        self.all_trades = self.all_trades[:500]
        self.equity_curve.append(self.balance)
        self.equity_curve = self.equity_curve[-500:]

        return new_trades

    def _generate_trade(self, profile: TraderProfile) -> SimulatedTrade:
        """Generate a single simulated trade for a profile."""
        self.trade_counter += 1

        is_win = random.random() < profile.win_rate
        spread = profile.avg_spread * (0.5 + random.random())
        size = profile.avg_trade_size * (0.6 + random.random() * 0.8)

        if is_win:
            profit = size * spread * (0.3 + random.random() * 0.7)
        else:
            profit = -(size * spread * (0.2 + random.random() * 0.5))

        events = SAMPLE_EVENTS.get(profile.id, ["Unknown event"])
        event = random.choice(events)

        buy_platform = random.choice(profile.markets)
        sell_platform = random.choice(profile.markets)
        while sell_platform == buy_platform and len(profile.markets) > 1:
            sell_platform = random.choice(profile.markets)

        buy_price = 0.3 + random.random() * 0.4
        sell_price = buy_price + (spread if is_win else -spread * 0.3)
        sell_price = max(0.01, min(0.99, sell_price))

        return SimulatedTrade(
            id=f"{profile.id}-{self.trade_counter}-{int(time.time())}",
            profile_id=profile.id,
            event=event,
            buy_platform=buy_platform,
            sell_platform=sell_platform,
            buy_price=round(buy_price, 4),
            sell_price=round(sell_price, 4),
            size=round(size, 2),
            profit=round(profit, 2),
            spread_pct=round(spread * 100, 2),
            timestamp=datetime.now(),
            is_win=is_win,
        )

    def reset_daily(self):
        """Reset daily P&L counters and un-halt profiles."""
        for state in self.profile_states.values():
            state.daily_pnl = 0.0
            state.is_halted = False

    def get_summary(self) -> dict:
        """Portfolio-level summary stats."""
        total_trades = len(self.all_trades)
        wins = sum(1 for t in self.all_trades if t.is_win)
        return {
            "balance": round(self.balance, 2),
            "total_pnl": round(self.balance - self.starting_balance, 2),
            "total_trades": total_trades,
            "win_rate": round(wins / total_trades * 100, 1) if total_trades > 0 else 0,
            "active_profiles": len([s for s in self.profile_states.values() if not s.is_halted]),
        }
