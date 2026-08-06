"""
BTC 5-Min Arb Bot — Main Loop

This is the brain. Every poll_interval seconds it:

  1. Gets current BTC price from Binance
  2. Estimates 5-min volatility from recent candles
  3. Finds active short-duration BTC markets on Kalshi + Polymarket
  4. For each market:
     a. Calculates "true" probability using our model
     b. Compares to market's implied probability
     c. If edge > threshold → trade (or log in dry-run mode)
  5. Tracks all positions and P&L

Pipeline: Binance price → probability model → Kalshi/Polymarket trade
"""

import asyncio
import math
import time
import logging
from dataclasses import dataclass, field

from .config import BotConfig
from .binance_feed import BinanceFeed
from .kalshi_client import KalshiClient, KalshiBtcMarket
from .polymarket_client import PolymarketClient, BtcMarket
from .probability_engine import calculate_probability, calculate_range_probability, calculate_edge

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("btc-5min-bot")


@dataclass
class Trade:
    """Record of a trade (executed or dry-run)."""
    timestamp: float
    platform: str           # "kalshi" or "polymarket"
    market_id: str          # ticker or condition_id
    market_question: str
    strike_price: float
    btc_price: float
    direction: str          # "YES" or "NO"
    true_prob: float
    market_prob: float
    edge: float
    size: float
    price: float            # execution price
    minutes_left: float
    status: str             # "DRY_RUN", "FILLED", "FAILED"


@dataclass
class BotState:
    """Runtime state of the bot."""
    trades: list[Trade] = field(default_factory=list)
    daily_pnl: float = 0.0
    daily_trades: int = 0
    open_positions: int = 0
    start_time: float = field(default_factory=time.time)
    volatility: float = 0.0
    btc_price: float = 0.0
    last_vol_update: float = 0.0


class BtcArbBot:
    """
    The main bot class. Scans both Kalshi and Polymarket.

    Usage:
        config = BotConfig.from_env()
        bot = BtcArbBot(config)
        await bot.run()       # runs forever
        # or
        await bot.scan_once() # single scan (for testing)
    """

    def __init__(self, config: BotConfig):
        self.config = config
        self.state = BotState()

        # Price feed
        self.binance = BinanceFeed(rest_url=config.binance_rest_url)

        # Kalshi — primary platform for short-duration BTC markets
        self.kalshi = KalshiClient(
            api_key_id=config.kalshi_api_key_id,
            private_key_path=config.kalshi_private_key_path,
            use_demo=config.kalshi_use_demo,
        )

        # Polymarket — secondary, check for 5-min markets if they appear
        self.polymarket = PolymarketClient(
            api_key=config.polymarket_api_key,
            api_secret=config.polymarket_api_secret,
            api_passphrase=config.polymarket_api_passphrase,
            private_key=config.polymarket_private_key,
        )

    async def run(self):
        """Main loop — runs until stopped."""
        logger.info("=" * 60)
        logger.info("BTC Arb Bot starting")
        logger.info(f"  Mode:        {'DRY RUN' if self.config.dry_run else 'LIVE'}")
        logger.info(f"  Platforms:   Kalshi + Polymarket")
        logger.info(f"  Kalshi:      {self.config.kalshi_series}")
        logger.info(f"  Min edge:    {self.config.min_edge * 100:.1f}%")
        logger.info(f"  Max size:    ${self.config.max_position_size}")
        logger.info(f"  Poll every:  {self.config.poll_interval}s")
        logger.info("=" * 60)

        try:
            # Initial volatility estimate
            await self._update_volatility()

            while True:
                try:
                    await self.scan_once()
                except Exception as e:
                    logger.error(f"Scan error: {e}", exc_info=True)

                await asyncio.sleep(self.config.poll_interval)

        except KeyboardInterrupt:
            logger.info("Bot stopped by user")
        finally:
            await self.shutdown()

    async def scan_once(self):
        """
        Single scan iteration — the core pipeline.

        Binance price → volatility → find markets → calculate edge → trade
        """
        # ── Step 1: Get current BTC price ───────────────────────
        btc_price = await self.binance.get_price()
        self.state.btc_price = btc_price

        # ── Step 2: Update volatility every 5 min ───────────────
        now = time.time()
        if now - self.state.last_vol_update > 300:
            await self._update_volatility()

        vol = self.state.volatility
        if vol <= 0:
            logger.warning("Volatility is zero — skipping scan")
            return

        # ── Step 3: Fetch markets from both platforms ───────────
        # Run both in parallel
        kalshi_task = self._scan_kalshi(btc_price, vol)
        poly_task = self._scan_polymarket(btc_price, vol)
        await asyncio.gather(kalshi_task, poly_task)

    # ── Kalshi scanning ─────────────────────────────────────────

    async def _scan_kalshi(self, btc_price: float, vol: float):
        """Scan Kalshi for tradeable BTC markets."""
        series = [s.strip() for s in self.config.kalshi_series.split(",")]

        try:
            markets = await self.kalshi.get_active_btc_markets(series=series)
        except Exception as e:
            logger.error(f"Kalshi scan failed: {e}")
            return

        if not markets:
            logger.debug("No active Kalshi BTC markets")
            return

        logger.info(
            f"[Kalshi] {len(markets)} markets | "
            f"BTC=${btc_price:,.2f} | vol={vol:.5f}"
        )

        for market in markets:
            await self._evaluate_kalshi_market(market, btc_price, vol)

    async def _evaluate_kalshi_market(
        self, market: KalshiBtcMarket, btc_price: float, vol: float
    ):
        """Evaluate a Kalshi market for probability arb."""
        # Scale volatility to match time-to-expiry
        # Base vol is per-5-min. Scale by sqrt(time) for different durations.
        time_scale = math.sqrt(market.minutes_left / 5.0) if market.minutes_left > 0 else 1.0
        scaled_vol = vol * time_scale

        # Calculate true probability based on market kind
        if market.market_kind == "range" and market.floor_strike > 0 and market.cap_strike > 0:
            true_prob = calculate_range_probability(
                current_price=btc_price,
                floor_strike=market.floor_strike,
                cap_strike=market.cap_strike,
                volatility=scaled_vol,
            )
            label = f"${market.floor_strike:,.0f}-${market.cap_strike:,.0f}"
        elif market.market_kind == "above" and market.floor_strike > 0:
            true_prob = calculate_probability(
                current_price=btc_price,
                strike_price=market.floor_strike,
                volatility=scaled_vol,
            )
            label = f">${market.floor_strike:,.0f}"
        elif market.market_kind == "below" and market.cap_strike > 0:
            true_prob = 1.0 - calculate_probability(
                current_price=btc_price,
                strike_price=market.cap_strike,
                volatility=scaled_vol,
            )
            label = f"<${market.cap_strike:,.0f}"
        else:
            return  # can't evaluate

        # Use mid of bid/ask as the market's implied probability
        if market.yes_bid > 0 and market.yes_ask > 0:
            market_prob = (market.yes_bid + market.yes_ask) / 2
        elif market.last_price > 0:
            market_prob = market.last_price
        else:
            return  # no price data, skip

        edge_info = calculate_edge(true_prob, market_prob)
        edge = edge_info["edge"]
        direction = edge_info["direction"]

        logger.info(
            f"  [K] {label:25s} | "
            f"{market.minutes_left:5.1f}m | "
            f"model={true_prob:.3f} vs mkt={market_prob:.3f} | "
            f"edge={edge:+.3f} ({direction})"
        )

        if edge < self.config.min_edge:
            return

        if not self._passes_risk_checks():
            return

        await self._execute_kalshi_trade(market, edge_info, btc_price)

    async def _execute_kalshi_trade(
        self, market: KalshiBtcMarket, edge_info: dict, btc_price: float
    ):
        """Place a trade on Kalshi (or log in dry-run)."""
        direction = edge_info["direction"]
        edge = edge_info["edge"]
        true_prob = edge_info["true_probability"]

        # Determine price — buy at the ask to get filled
        if direction == "YES":
            price = market.yes_ask if market.yes_ask > 0 else market.last_price
        else:
            price = market.no_ask if market.no_ask > 0 else (1.0 - market.last_price)

        # Size in contracts: max_position_size / price
        count = max(1, int(self.config.max_position_size / price)) if price > 0 else 1
        cost = count * price

        trade = Trade(
            timestamp=time.time(),
            platform="kalshi",
            market_id=market.ticker,
            market_question=market.title,
            strike_price=market.strike_price,
            btc_price=btc_price,
            direction=direction,
            true_prob=true_prob,
            market_prob=(market.yes_bid + market.yes_ask) / 2 if market.yes_ask else market.last_price,
            edge=edge,
            size=cost,
            price=price,
            minutes_left=market.minutes_left,
            status="DRY_RUN" if self.config.dry_run else "PENDING",
        )

        if self.config.dry_run:
            logger.info(
                f"  *** DRY RUN — KALSHI ***\n"
                f"      Ticker:    {market.ticker}\n"
                f"      Market:    {market.title}\n"
                f"      Direction: BUY {direction} @ ${price:.2f}\n"
                f"      Contracts: {count} (${cost:.2f})\n"
                f"      Edge:      {edge:.3f} ({edge * 100:.1f}%)\n"
                f"      Model:     {true_prob:.3f} vs Market: {trade.market_prob:.3f}\n"
                f"      BTC:       ${btc_price:,.2f} → Strike: ${market.strike_price:,.0f}\n"
                f"      Resolves:  {market.minutes_left:.1f} min"
            )
        else:
            price_cents = int(price * 100)
            result = await self.kalshi.place_order(
                ticker=market.ticker,
                side=direction.lower(),
                action="buy",
                price_cents=price_cents,
                count=count,
            )

            if result.get("success"):
                trade.status = "FILLED"
                self.state.open_positions += 1
                logger.info(f"  *** KALSHI FILLED *** BUY {count}x {direction} @ {price_cents}¢")
            else:
                trade.status = "FAILED"
                logger.error(f"  *** KALSHI FAILED *** {result.get('error')}")

        self.state.trades.append(trade)
        self.state.daily_trades += 1

    # ── Polymarket scanning ─────────────────────────────────────

    async def _scan_polymarket(self, btc_price: float, vol: float):
        """Scan Polymarket for tradeable BTC markets."""
        try:
            markets = await self.polymarket.get_active_btc_markets()
        except Exception as e:
            logger.error(f"Polymarket scan failed: {e}")
            return

        if not markets:
            return  # silent — Polymarket often has no short-term BTC markets

        logger.info(
            f"[Polymarket] {len(markets)} markets | "
            f"BTC=${btc_price:,.2f} | vol={vol:.5f}"
        )

        for market in markets:
            await self._evaluate_poly_market(market, btc_price, vol)

    async def _evaluate_poly_market(
        self, market: BtcMarket, btc_price: float, vol: float
    ):
        """Evaluate a Polymarket market for probability arb."""
        time_scale = math.sqrt(market.minutes_left / 5.0) if market.minutes_left > 0 else 1.0
        scaled_vol = vol * time_scale

        true_prob = calculate_probability(
            current_price=btc_price,
            strike_price=market.strike_price,
            volatility=scaled_vol,
        )

        edge_info = calculate_edge(true_prob, market.yes_price)
        edge = edge_info["edge"]
        direction = edge_info["direction"]

        logger.info(
            f"  [P] {market.question[:45]:45s} | "
            f"strike=${market.strike_price:,.0f} | "
            f"{market.minutes_left:5.1f}m | "
            f"model={true_prob:.3f} vs mkt={market.yes_price:.3f} | "
            f"edge={edge:+.3f} ({direction})"
        )

        if edge < self.config.min_edge:
            return
        if not self._passes_risk_checks():
            return

        await self._execute_poly_trade(market, edge_info, btc_price)

    async def _execute_poly_trade(
        self, market: BtcMarket, edge_info: dict, btc_price: float
    ):
        """Place a trade on Polymarket (or log in dry-run)."""
        direction = edge_info["direction"]
        edge = edge_info["edge"]
        true_prob = edge_info["true_probability"]

        if direction == "YES":
            token_id = market.token_id_yes
            price = market.yes_price
        else:
            token_id = market.token_id_no
            price = market.no_price

        size = self.config.max_position_size

        trade = Trade(
            timestamp=time.time(),
            platform="polymarket",
            market_id=market.condition_id,
            market_question=market.question,
            strike_price=market.strike_price,
            btc_price=btc_price,
            direction=direction,
            true_prob=true_prob,
            market_prob=market.yes_price,
            edge=edge,
            size=size,
            price=price,
            minutes_left=market.minutes_left,
            status="DRY_RUN" if self.config.dry_run else "PENDING",
        )

        if self.config.dry_run:
            logger.info(
                f"  *** DRY RUN — POLYMARKET ***\n"
                f"      Market:    {market.question}\n"
                f"      Direction: BUY {direction} @ ${price:.3f}\n"
                f"      Size:      ${size:.2f}\n"
                f"      Edge:      {edge:.3f} ({edge * 100:.1f}%)\n"
                f"      Model:     {true_prob:.3f} vs Market: {market.yes_price:.3f}\n"
                f"      BTC:       ${btc_price:,.2f} → Strike: ${market.strike_price:,.0f}\n"
                f"      Resolves:  {market.minutes_left:.1f} min"
            )
        else:
            result = await self.polymarket.place_order(
                token_id=token_id, side="BUY", price=price, size=size,
            )
            if result.get("success"):
                trade.status = "FILLED"
                self.state.open_positions += 1
            else:
                trade.status = "FAILED"
                logger.error(f"  *** POLYMARKET FAILED *** {result.get('error')}")

        self.state.trades.append(trade)
        self.state.daily_trades += 1

    # ── Shared ──────────────────────────────────────────────────

    def _passes_risk_checks(self) -> bool:
        """Gate all trades through risk limits."""
        if self.state.daily_trades >= self.config.max_daily_trades:
            logger.warning("Daily trade limit reached")
            return False
        if self.state.open_positions >= self.config.max_open_positions:
            logger.warning("Max open positions reached")
            return False
        if self.state.daily_pnl <= -self.config.daily_loss_limit:
            logger.warning("Daily loss limit hit — stopping trades")
            return False
        return True

    async def _update_volatility(self):
        """Refresh the 5-min volatility estimate."""
        try:
            vol = await self.binance.get_5min_volatility(
                lookback=self.config.volatility_lookback
            )
            self.state.volatility = vol
            self.state.last_vol_update = time.time()
        except Exception as e:
            logger.error(f"Volatility update failed: {e}")

    async def shutdown(self):
        """Clean up resources."""
        await self.binance.close()
        await self.kalshi.close()
        await self.polymarket.close()
        logger.info("Bot shut down")

    def get_status(self) -> dict:
        """Get current bot status for dashboard/API."""
        return {
            "running": True,
            "mode": "dry_run" if self.config.dry_run else "live",
            "btc_price": self.state.btc_price,
            "volatility": self.state.volatility,
            "daily_trades": self.state.daily_trades,
            "daily_pnl": self.state.daily_pnl,
            "open_positions": self.state.open_positions,
            "total_trades": len(self.state.trades),
            "recent_trades": [
                {
                    "time": t.timestamp,
                    "platform": t.platform,
                    "market": t.market_question,
                    "direction": t.direction,
                    "edge": t.edge,
                    "price": t.price,
                    "size": t.size,
                    "minutes_left": t.minutes_left,
                    "status": t.status,
                }
                for t in self.state.trades[-10:]
            ],
        }
