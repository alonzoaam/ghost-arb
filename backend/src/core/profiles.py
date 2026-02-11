"""
Phantom Arb — Trader Profile Definitions

Each profile = an independent arb bot targeting specific markets.
Add new profiles by appending to PROFILES list.

TODO Phase 1: Add runtime state tracking (active, current P&L, trade count)
TODO Phase 2: Load market-specific config (API endpoints, fee structures)
TODO Phase 3: Per-profile risk limits and execution params
"""

from dataclasses import dataclass
from typing import Literal


@dataclass
class TraderProfile:
    id: str
    name: str
    description: str
    markets: list[str]
    asset: str
    icon: str
    strategy: str
    avg_spread: float
    win_rate: float
    avg_trade_size: float
    trade_frequency: int       # trades per hour
    risk_level: Literal["Low", "Medium", "High"]
    is_active: bool = False


PROFILES: list[TraderProfile] = [
    TraderProfile(
        id="btc-arb", name="BTC Price Arb",
        description="Bitcoin price prediction arbitrage between Polymarket & Kalshi",
        markets=["Polymarket", "Kalshi"], asset="BTC", icon="₿",
        strategy="Cross-platform BTC price threshold contract spreads. "
                 "Buy YES on one platform + NO on other when combined < $1.00.",
        avg_spread=0.032, win_rate=0.72, avg_trade_size=150,
        trade_frequency=8, risk_level="Medium",
    ),
    TraderProfile(
        id="politics-arb", name="Political Events",
        description="Political event arbitrage across prediction markets",
        markets=["Polymarket", "Kalshi", "PredictIt"], asset="GOV", icon="🏛",
        strategy="Election/legislation outcome price gaps across platforms with different user bases.",
        avg_spread=0.048, win_rate=0.65, avg_trade_size=200,
        trade_frequency=3, risk_level="High",
    ),
    TraderProfile(
        id="weather-arb", name="Weather Markets",
        description="Weather event arbitrage on temperature/hurricane markets",
        markets=["Kalshi"], asset="WX", icon="🌀",
        strategy="Weather derivative mispricing — retail traders don't check NOAA forecast models.",
        avg_spread=0.025, win_rate=0.78, avg_trade_size=100,
        trade_frequency=5, risk_level="Low",
    ),
    TraderProfile(
        id="crypto-vol", name="Crypto Volatility",
        description="ETH/SOL volatility event arbitrage",
        markets=["Polymarket", "Kalshi"], asset="ETH/SOL", icon="◈",
        strategy="Volatility bracket mispricing when sharp moves cause one platform to lag.",
        avg_spread=0.041, win_rate=0.68, avg_trade_size=175,
        trade_frequency=6, risk_level="High",
    ),
    TraderProfile(
        id="sports-arb", name="Sports Outcomes",
        description="Major sports event arbitrage",
        markets=["Kalshi", "Polymarket"], asset="SPORT", icon="⚡",
        strategy="Line movement lag between prediction markets and traditional sportsbooks.",
        avg_spread=0.022, win_rate=0.81, avg_trade_size=125,
        trade_frequency=4, risk_level="Low",
    ),
    TraderProfile(
        id="fed-rates", name="Fed Rate Bets",
        description="Interest rate decision arbitrage",
        markets=["Kalshi", "Polymarket", "CME"], asset="RATES", icon="📊",
        strategy="Fed funds rate probability gaps vs CME FedWatch implied probabilities.",
        avg_spread=0.019, win_rate=0.84, avg_trade_size=250,
        trade_frequency=2, risk_level="Low",
    ),
]


def get_profile(profile_id: str) -> TraderProfile | None:
    return next((p for p in PROFILES if p.id == profile_id), None)
