"""
BTC 5-Min Arb Bot — Binance Price Feed

Fetches BTC/USDT price data from Binance:
  1. Current price (spot)
  2. Recent 5-min candles (for volatility estimation)

No API key needed — Binance public endpoints are free.
"""

import asyncio
import math
import time
import logging

import aiohttp

logger = logging.getLogger(__name__)


class BinanceFeed:
    """Real-time BTC price + historical volatility from Binance."""

    def __init__(self, rest_url: str = "https://api.binance.com/api/v3"):
        self.rest_url = rest_url
        self.symbol = "BTCUSDT"
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    # ── Current Price ───────────────────────────────────────────

    async def get_price(self) -> float:
        """
        Get the current BTC/USDT spot price.

        Uses Binance ticker endpoint — fast, no auth needed.
        Returns price as a float (e.g., 67432.50).
        """
        session = await self._get_session()
        url = f"{self.rest_url}/ticker/price"
        params = {"symbol": self.symbol}

        async with session.get(url, params=params) as resp:
            resp.raise_for_status()
            data = await resp.json()
            price = float(data["price"])
            logger.debug(f"BTC price: ${price:,.2f}")
            return price

    # ── Historical Candles ──────────────────────────────────────

    async def get_candles(self, interval: str = "5m", limit: int = 100) -> list[dict]:
        """
        Fetch recent candles (OHLCV data).

        Args:
            interval: Candle interval — "1m", "5m", "15m", "1h", etc.
            limit: Number of candles to fetch (max 1000).

        Returns:
            List of dicts with: open, high, low, close, volume, close_time
        """
        session = await self._get_session()
        url = f"{self.rest_url}/klines"
        params = {
            "symbol": self.symbol,
            "interval": interval,
            "limit": limit,
        }

        async with session.get(url, params=params) as resp:
            resp.raise_for_status()
            raw = await resp.json()

        candles = []
        for k in raw:
            candles.append({
                "open_time": k[0],
                "open": float(k[1]),
                "high": float(k[2]),
                "low": float(k[3]),
                "close": float(k[4]),
                "volume": float(k[5]),
                "close_time": k[6],
            })

        return candles

    # ── Volatility ──────────────────────────────────────────────

    async def get_5min_volatility(self, lookback: int = 100) -> float:
        """
        Estimate 5-minute return volatility from recent candles.

        This is the KEY input to our probability model:
        - Fetch last N 5-min candles
        - Calculate log returns: ln(close_t / close_t-1)
        - Return standard deviation of those returns

        A typical value might be ~0.002 (0.2%) meaning BTC
        moves about 0.2% per 5-minute window on average.
        """
        candles = await self.get_candles(interval="5m", limit=lookback)

        if len(candles) < 2:
            raise ValueError("Not enough candle data for volatility calculation")

        # Calculate log returns between consecutive candles
        log_returns = []
        for i in range(1, len(candles)):
            prev_close = candles[i - 1]["close"]
            curr_close = candles[i]["close"]
            if prev_close > 0:
                log_returns.append(math.log(curr_close / prev_close))

        # Standard deviation of log returns = volatility
        n = len(log_returns)
        mean = sum(log_returns) / n
        variance = sum((r - mean) ** 2 for r in log_returns) / (n - 1)
        vol = math.sqrt(variance)

        logger.info(f"5-min volatility: {vol:.6f} ({vol * 100:.4f}%) from {n} candles")
        return vol
