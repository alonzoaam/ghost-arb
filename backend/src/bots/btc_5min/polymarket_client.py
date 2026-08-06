"""
BTC 5-Min Arb Bot — Polymarket Client

Handles:
  1. Finding active 5-minute BTC markets
  2. Reading orderbook prices
  3. Placing orders (when not in dry-run mode)

## Polymarket API Overview

Polymarket uses a CLOB (Central Limit Order Book) on Polygon.
- Markets have condition_ids (the question) and token_ids (YES/NO outcomes)
- You buy YES or NO shares at prices between $0.01 and $0.99
- If your outcome happens, shares pay out $1.00
- py_clob_client handles the crypto signing

## Finding 5-Min BTC Markets

Polymarket's /markets endpoint returns all active markets.
We filter by:
  - Keyword: "BTC" or "Bitcoin"
  - Duration: markets ending within ~10 minutes
  - Active: still accepting orders

Each market title looks something like:
  "Bitcoin above $67,500 at 12:05 PM ET?"

We parse the strike price from the title.
"""

import re
import time
import logging
from dataclasses import dataclass

import aiohttp

logger = logging.getLogger(__name__)

# Polymarket public REST API (no auth needed for reading)
GAMMA_API_URL = "https://gamma-api.polymarket.com"


@dataclass
class BtcMarket:
    """A single 5-min BTC market on Polymarket."""
    condition_id: str
    question: str
    token_id_yes: str
    token_id_no: str
    yes_price: float       # current best YES price (0.0-1.0)
    no_price: float        # current best NO price
    strike_price: float    # BTC target price parsed from title
    end_time: float        # unix timestamp when market resolves
    minutes_left: float    # time until resolution


class PolymarketClient:
    """Client for reading and trading Polymarket 5-min BTC markets."""

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        api_passphrase: str = "",
        private_key: str = "",
    ):
        self.api_key = api_key
        self.api_secret = api_secret
        self.api_passphrase = api_passphrase
        self.private_key = private_key
        self._session: aiohttp.ClientSession | None = None
        self._clob_client = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    def _init_clob_client(self):
        """
        Initialize the py_clob_client for authenticated operations (placing orders).
        Only needed when dry_run=False.
        """
        if self._clob_client is not None:
            return

        try:
            from py_clob_client.client import ClobClient
            from py_clob_client.clob_types import ApiCreds

            self._clob_client = ClobClient(
                host="https://clob.polymarket.com",
                key=self.private_key,
                chain_id=137,  # Polygon mainnet
                creds=ApiCreds(
                    api_key=self.api_key,
                    api_secret=self.api_secret,
                    api_passphrase=self.api_passphrase,
                ),
            )
            logger.info("CLOB client initialized")
        except ImportError:
            logger.error(
                "py_clob_client not installed. "
                "Run: pip install py_clob_client"
            )
            raise

    # ── Market Discovery ────────────────────────────────────────

    async def get_active_btc_markets(self) -> list[BtcMarket]:
        """
        Find all active 5-minute BTC prediction markets.

        Strategy:
        1. Query Polymarket's Gamma API for active markets tagged with "BTC"
        2. Filter for short-duration markets (resolving within ~10 min)
        3. Parse strike price from title
        4. Get current YES/NO prices from the orderbook
        """
        session = await self._get_session()

        # Gamma API — public, no auth needed
        # Search for active crypto/BTC markets
        url = f"{GAMMA_API_URL}/markets"
        params = {
            "active": "true",
            "closed": "false",
            "tag": "crypto",
            "limit": 100,
        }

        try:
            async with session.get(url, params=params) as resp:
                resp.raise_for_status()
                markets_raw = await resp.json()
        except Exception as e:
            logger.error(f"Failed to fetch markets: {e}")
            return []

        btc_markets = []
        now = time.time()

        for m in markets_raw:
            question = m.get("question", "")

            # Filter: must mention BTC/Bitcoin
            if not re.search(r"(?i)\b(btc|bitcoin)\b", question):
                continue

            # Parse end time
            end_date = m.get("end_date_iso", "")
            if not end_date:
                continue

            try:
                from datetime import datetime, timezone
                end_dt = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
                end_ts = end_dt.timestamp()
            except (ValueError, TypeError):
                continue

            # Filter: must resolve within ~10 minutes
            minutes_left = (end_ts - now) / 60
            if minutes_left < 0.5 or minutes_left > 10:
                continue

            # Parse strike price from question
            strike = self._parse_strike_price(question)
            if strike is None:
                continue

            # Get token IDs for YES/NO outcomes
            tokens = m.get("tokens", [])
            if len(tokens) < 2:
                continue

            # tokens[0] is typically YES, tokens[1] is NO
            yes_token = tokens[0]
            no_token = tokens[1]

            yes_price = float(yes_token.get("price", 0.5))
            no_price = float(no_token.get("price", 0.5))

            btc_markets.append(BtcMarket(
                condition_id=m.get("condition_id", ""),
                question=question,
                token_id_yes=yes_token.get("token_id", ""),
                token_id_no=no_token.get("token_id", ""),
                yes_price=yes_price,
                no_price=no_price,
                strike_price=strike,
                end_time=end_ts,
                minutes_left=round(minutes_left, 1),
            ))

        logger.info(f"Found {len(btc_markets)} active 5-min BTC markets")
        return btc_markets

    def _parse_strike_price(self, question: str) -> float | None:
        """
        Extract the BTC strike price from a market question.

        Examples:
            "Bitcoin above $67,500 at 12:05 PM ET?" → 67500.0
            "Will BTC be over $68,000.50 by 3:00pm?" → 68000.50
            "BTC >= $100,000 at 12:00 UTC?" → 100000.0
        """
        # Match dollar amounts with optional commas and decimals
        match = re.search(r"\$([0-9,]+(?:\.[0-9]+)?)", question)
        if match:
            price_str = match.group(1).replace(",", "")
            try:
                return float(price_str)
            except ValueError:
                pass
        return None

    # ── Orderbook ───────────────────────────────────────────────

    async def get_orderbook_price(self, token_id: str) -> dict:
        """
        Get the best bid/ask for a token from the CLOB.

        Returns dict with: best_bid, best_ask, mid_price, spread
        """
        session = await self._get_session()
        url = f"https://clob.polymarket.com/book"
        params = {"token_id": token_id}

        try:
            async with session.get(url, params=params) as resp:
                resp.raise_for_status()
                book = await resp.json()

            bids = book.get("bids", [])
            asks = book.get("asks", [])

            best_bid = float(bids[0]["price"]) if bids else 0.0
            best_ask = float(asks[0]["price"]) if asks else 1.0
            mid = (best_bid + best_ask) / 2

            return {
                "best_bid": best_bid,
                "best_ask": best_ask,
                "mid_price": mid,
                "spread": best_ask - best_bid,
            }
        except Exception as e:
            logger.error(f"Failed to get orderbook for {token_id}: {e}")
            return {"best_bid": 0.0, "best_ask": 1.0, "mid_price": 0.5, "spread": 1.0}

    # ── Order Placement ─────────────────────────────────────────

    async def place_order(
        self,
        token_id: str,
        side: str,
        price: float,
        size: float,
    ) -> dict:
        """
        Place a limit order on Polymarket.

        Args:
            token_id: The YES or NO token ID
            side: "BUY" or "SELL"
            price: Limit price (0.01-0.99)
            size: Number of shares (in USDC terms)

        Returns:
            Order result dict
        """
        self._init_clob_client()

        try:
            from py_clob_client.clob_types import OrderArgs, OrderType
            from py_clob_client.order_builder.constants import BUY, SELL

            order_side = BUY if side.upper() == "BUY" else SELL

            order_args = OrderArgs(
                price=price,
                size=size,
                side=order_side,
                token_id=token_id,
            )

            # Create a signed order and post it to the CLOB
            signed_order = self._clob_client.create_order(order_args)
            result = self._clob_client.post_order(signed_order, OrderType.GTC)

            logger.info(f"Order placed: {side} {size} @ {price} → {result}")
            return {"success": True, "result": result}

        except Exception as e:
            logger.error(f"Order failed: {e}")
            return {"success": False, "error": str(e)}
