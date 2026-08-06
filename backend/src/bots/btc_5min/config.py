"""
BTC 5-Min Arb Bot — Configuration

All tuneable parameters in one place.
"""

import os
from dataclasses import dataclass


@dataclass
class BotConfig:
    # ── Kalshi ──────────────────────────────────────────────────
    kalshi_api_key_id: str = ""
    kalshi_private_key_path: str = ""    # path to RSA PEM file
    kalshi_use_demo: bool = False        # True = use demo/sandbox API
    kalshi_series: str = "KXBTC15M,KXBTC"  # comma-separated series to scan

    # ── Polymarket ──────────────────────────────────────────────
    polymarket_host: str = "https://clob.polymarket.com"
    polymarket_api_key: str = ""
    polymarket_api_secret: str = ""
    polymarket_api_passphrase: str = ""
    polymarket_private_key: str = ""     # Polygon wallet private key

    # ── Binance ─────────────────────────────────────────────────
    # Using binance.us — binance.com returns 451 from US IPs
    binance_rest_url: str = "https://api.binance.us/api/v3"
    binance_ws_url: str = "wss://stream.binance.us:9443/ws"

    # ── Strategy ────────────────────────────────────────────────
    # Minimum edge (our probability - market probability) to trade
    min_edge: float = 0.05  # 5% — conservative start

    # How many recent 5-min candles to use for volatility estimation
    volatility_lookback: int = 100

    # ── Risk Management ─────────────────────────────────────────
    max_position_size: float = 10.0   # max USDC/USD per trade (start tiny)
    max_open_positions: int = 3       # don't stack too many bets
    daily_loss_limit: float = 50.0    # stop trading if down this much today
    max_daily_trades: int = 50        # circuit breaker

    # ── Execution ───────────────────────────────────────────────
    poll_interval: float = 15.0  # seconds between market scans
    dry_run: bool = True         # True = log trades but don't execute

    @classmethod
    def from_env(cls) -> "BotConfig":
        """Load config from environment variables."""
        return cls(
            # Kalshi
            kalshi_api_key_id=os.getenv("KALSHI_API_KEY_ID", ""),
            kalshi_private_key_path=os.getenv("KALSHI_PRIVATE_KEY_PATH", ""),
            kalshi_use_demo=os.getenv("KALSHI_USE_DEMO", "false").lower() == "true",
            kalshi_series=os.getenv("KALSHI_SERIES", "KXBTC15M,KXBTC"),
            # Polymarket
            polymarket_api_key=os.getenv("POLYMARKET_API_KEY", ""),
            polymarket_api_secret=os.getenv("POLYMARKET_API_SECRET", ""),
            polymarket_api_passphrase=os.getenv("POLYMARKET_PASSPHRASE", ""),
            polymarket_private_key=os.getenv("POLYMARKET_PRIVATE_KEY", ""),
            # Strategy
            min_edge=float(os.getenv("MIN_EDGE", "0.05")),
            max_position_size=float(os.getenv("MAX_POSITION_SIZE", "10")),
            daily_loss_limit=float(os.getenv("DAILY_LOSS_LIMIT", "50")),
            dry_run=os.getenv("DRY_RUN", "true").lower() == "true",
        )
