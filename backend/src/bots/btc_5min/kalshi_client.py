"""
BTC 5-Min Arb Bot — Kalshi Client

Kalshi has the short-duration BTC markets we want:
  - KXBTC15M — 15-minute Bitcoin price (above/below)
  - KXBTC    — Hourly Bitcoin price brackets

## Kalshi API Overview

- Base: https://api.elections.kalshi.com/trade-api/v2
- Auth: RSA-PSS SHA-256 signing (for orders). Market data is public.
- Markets are binary contracts: YES pays $1.00, NO pays $1.00
- Prices in cents (1-99) or dollars ("0.01"-"0.99")

## Market Structure

Series → Event → Market (contract)

Example:
  Series:  KXBTC15M (15-min BTC)
  Event:   KXBTC15M-26MAR181715 (March 18, 2026, 17:15 settlement)
  Markets: Multiple contracts per event, each with a different strike
           "Bitcoin above $74,000?" YES @ $0.55 / NO @ $0.45

## Settlement

Uses CF Benchmarks Real-Time Index: average of 60 price points
(1 per second) in the final 60 seconds before expiry.
"""

import base64
import time
import uuid
import logging
from dataclasses import dataclass
from urllib.parse import urlparse

import aiohttp

logger = logging.getLogger(__name__)

BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"
DEMO_URL = "https://demo-api.kalshi.co/trade-api/v2"


@dataclass
class KalshiBtcMarket:
    """A single Kalshi BTC contract."""
    ticker: str             # e.g. "KXBTC-26MAR1808-B74050"
    event_ticker: str       # e.g. "KXBTC-26MAR1808"
    title: str              # e.g. "Bitcoin price range on Mar 18, 2026?"
    subtitle: str           # e.g. "$73,900 to 73,999.99"
    floor_strike: float     # lower bound of range (e.g., 73900.0)
    cap_strike: float       # upper bound of range (e.g., 73999.99)
    market_kind: str        # "range" or "above" or "below"
    yes_bid: float          # best YES bid (0.0-1.0)
    yes_ask: float          # best YES ask
    no_bid: float           # best NO bid
    no_ask: float           # best NO ask
    last_price: float
    volume: float
    close_time: int         # unix timestamp
    minutes_left: float
    status: str             # "open", "closed", etc.

    @property
    def strike_price(self) -> float:
        """Midpoint of range, or the single strike for above/below."""
        if self.floor_strike > 0 and self.cap_strike > 0:
            return (self.floor_strike + self.cap_strike) / 2
        return self.floor_strike or self.cap_strike


class KalshiClient:
    """
    Client for Kalshi's trading API.

    Reading market data is PUBLIC (no auth needed).
    Placing orders requires RSA key authentication.
    """

    def __init__(
        self,
        api_key_id: str = "",
        private_key_path: str = "",
        use_demo: bool = False,
    ):
        self.api_key_id = api_key_id
        self.private_key_path = private_key_path
        self.base_url = DEMO_URL if use_demo else BASE_URL
        self._session: aiohttp.ClientSession | None = None
        self._private_key = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    # ── Authentication ──────────────────────────────────────────

    def _load_private_key(self):
        """Load RSA private key for request signing."""
        if self._private_key is not None:
            return

        try:
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.backends import default_backend

            with open(self.private_key_path, "rb") as f:
                self._private_key = serialization.load_pem_private_key(
                    f.read(), password=None, backend=default_backend()
                )
            logger.info("Kalshi RSA key loaded")
        except ImportError:
            raise ImportError(
                "cryptography package required for Kalshi auth. "
                "Run: pip install cryptography"
            )
        except FileNotFoundError:
            raise FileNotFoundError(
                f"Kalshi private key not found: {self.private_key_path}"
            )

    def _sign_request(self, method: str, path: str) -> dict:
        """
        Generate auth headers for a Kalshi API request.

        Signs: "{timestamp_ms}{METHOD}{path_without_query}"
        with RSA-PSS SHA-256.
        """
        self._load_private_key()

        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        timestamp_ms = str(int(time.time() * 1000))
        # Strip query params for signing
        path_no_query = path.split("?")[0]
        message = f"{timestamp_ms}{method}{path_no_query}".encode("utf-8")

        signature = self._private_key.sign(
            message,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.DIGEST_LENGTH,
            ),
            hashes.SHA256(),
        )

        return {
            "KALSHI-ACCESS-KEY": self.api_key_id,
            "KALSHI-ACCESS-TIMESTAMP": timestamp_ms,
            "KALSHI-ACCESS-SIGNATURE": base64.b64encode(signature).decode("utf-8"),
        }

    # ── Market Discovery ────────────────────────────────────────

    async def get_active_btc_markets(
        self,
        series: list[str] | None = None,
    ) -> list[KalshiBtcMarket]:
        """
        Fetch active short-duration BTC markets.

        Args:
            series: Series tickers to scan. Defaults to 15-min and hourly.

        Returns:
            List of KalshiBtcMarket with parsed strike prices and current quotes.
        """
        if series is None:
            series = ["KXBTC15M", "KXBTC"]

        session = await self._get_session()
        all_markets = []
        now = time.time()

        for series_ticker in series:
            url = f"{self.base_url}/markets"
            params = {
                "series_ticker": series_ticker,
                "status": "open",
                "limit": 200,
            }

            try:
                async with session.get(url, params=params) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        logger.error(f"Kalshi API {resp.status}: {body[:200]}")
                        continue
                    data = await resp.json()
            except Exception as e:
                logger.error(f"Kalshi request failed for {series_ticker}: {e}")
                continue

            markets_raw = data.get("markets", [])
            logger.info(f"Kalshi {series_ticker}: {len(markets_raw)} open markets")

            for m in markets_raw:
                close_ts = m.get("close_time")
                if not close_ts:
                    continue

                # Parse close_time (ISO format or unix)
                if isinstance(close_ts, str):
                    try:
                        from datetime import datetime, timezone
                        dt = datetime.fromisoformat(close_ts.replace("Z", "+00:00"))
                        close_unix = dt.timestamp()
                    except (ValueError, TypeError):
                        continue
                else:
                    close_unix = close_ts

                minutes_left = (close_unix - now) / 60
                if minutes_left < 0.5:
                    continue  # about to close, skip

                title = m.get("title", "")
                subtitle = m.get("subtitle", m.get("yes_sub_title", ""))

                # Use floor_strike / cap_strike from API (much more reliable
                # than parsing from title text)
                floor = self._to_float(m.get("floor_strike"))
                cap = self._to_float(m.get("cap_strike"))

                # Determine market kind
                if floor > 0 and cap > 0:
                    market_kind = "range"
                elif floor > 0:
                    # Has floor only → "above $floor" market
                    market_kind = "above"
                elif cap > 0:
                    # Has cap only → "below $cap" market
                    market_kind = "below"
                else:
                    # Fallback: try parsing from text
                    strike = self._parse_strike(title, subtitle)
                    if strike:
                        floor = strike
                        market_kind = "above"
                    else:
                        continue  # can't determine strike, skip

                # Get current prices (dollar strings like "0.4200")
                yes_bid = self._to_float(m.get("yes_bid_dollars", m.get("yes_bid", 0)))
                yes_ask = self._to_float(m.get("yes_ask_dollars", m.get("yes_ask", 0)))
                no_bid = self._to_float(m.get("no_bid_dollars", m.get("no_bid", 0)))
                no_ask = self._to_float(m.get("no_ask_dollars", m.get("no_ask", 0)))
                last = self._to_float(m.get("last_price_dollars", m.get("last_price", 0)))

                # Convert cent-based prices if needed (1-99 → 0.01-0.99)
                if yes_bid > 1:
                    yes_bid /= 100
                if yes_ask > 1:
                    yes_ask /= 100
                if no_bid > 1:
                    no_bid /= 100
                if no_ask > 1:
                    no_ask /= 100
                if last > 1:
                    last /= 100

                all_markets.append(KalshiBtcMarket(
                    ticker=m.get("ticker", ""),
                    event_ticker=m.get("event_ticker", ""),
                    title=title,
                    subtitle=subtitle,
                    floor_strike=floor,
                    cap_strike=cap,
                    market_kind=market_kind,
                    yes_bid=yes_bid,
                    yes_ask=yes_ask,
                    no_bid=no_bid,
                    no_ask=no_ask,
                    last_price=last,
                    volume=self._to_float(m.get("volume", m.get("volume_fp", 0))),
                    close_time=int(close_unix),
                    minutes_left=round(minutes_left, 1),
                    status=m.get("status", ""),
                ))

        # Sort by time to expiry (nearest first)
        all_markets.sort(key=lambda m: m.minutes_left)
        logger.info(f"Total active Kalshi BTC markets: {len(all_markets)}")
        return all_markets

    def _parse_strike(self, title: str, subtitle: str) -> float | None:
        """
        Extract strike price from Kalshi market title.

        Examples:
            "Bitcoin above $74,000?"           → 74000.0
            "$73,500 to $74,000"               → 73750.0 (midpoint for ranges)
            "Will Bitcoin be above $74,250.00?" → 74250.0
        """
        import re
        text = f"{title} {subtitle}"

        # Try to find "above $X" or "below $X" pattern first
        match = re.search(r"(?:above|over|below|under)\s*\$([0-9,]+(?:\.[0-9]+)?)", text, re.I)
        if match:
            return float(match.group(1).replace(",", ""))

        # Try to find a range "$X to $Y" and take midpoint
        range_match = re.search(
            r"\$([0-9,]+(?:\.[0-9]+)?)\s*(?:to|-)\s*\$([0-9,]+(?:\.[0-9]+)?)",
            text,
        )
        if range_match:
            low = float(range_match.group(1).replace(",", ""))
            high = float(range_match.group(2).replace(",", ""))
            return (low + high) / 2

        # Fallback: any dollar amount
        match = re.search(r"\$([0-9,]+(?:\.[0-9]+)?)", text)
        if match:
            return float(match.group(1).replace(",", ""))

        return None

    def _to_float(self, val) -> float:
        """Safely convert API value to float."""
        if val is None:
            return 0.0
        try:
            return float(str(val))
        except (ValueError, TypeError):
            return 0.0

    # ── Orderbook ───────────────────────────────────────────────

    async def get_orderbook(self, ticker: str, depth: int = 10) -> dict:
        """
        Get orderbook for a specific market.

        Returns:
            {
                "yes_bids": [(price, size), ...],  # sorted best first
                "no_bids": [(price, size), ...],
                "best_yes_bid": float,
                "best_yes_ask": float,
                "spread": float,
            }
        """
        session = await self._get_session()
        url = f"{self.base_url}/markets/{ticker}/orderbook"
        params = {"depth": depth}

        try:
            async with session.get(url, params=params) as resp:
                if resp.status != 200:
                    return {"error": await resp.text()}
                data = await resp.json()
        except Exception as e:
            return {"error": str(e)}

        # Parse orderbook — Kalshi shows bids only
        # YES bid at $X = NO ask at $(1-X)
        ob = data.get("orderbook_fp", data.get("orderbook", {}))
        yes_raw = ob.get("yes_dollars", ob.get("yes", []))
        no_raw = ob.get("no_dollars", ob.get("no", []))

        yes_bids = [(float(p), float(s)) for p, s in yes_raw] if yes_raw else []
        no_bids = [(float(p), float(s)) for p, s in no_raw] if no_raw else []

        # Best YES bid is last element (sorted ascending)
        best_yes_bid = yes_bids[-1][0] if yes_bids else 0.0
        # Best YES ask = 1 - best NO bid
        best_no_bid = no_bids[-1][0] if no_bids else 0.0
        best_yes_ask = 1.0 - best_no_bid if best_no_bid > 0 else 1.0

        return {
            "yes_bids": list(reversed(yes_bids)),  # best first
            "no_bids": list(reversed(no_bids)),
            "best_yes_bid": best_yes_bid,
            "best_yes_ask": best_yes_ask,
            "mid_price": (best_yes_bid + best_yes_ask) / 2 if best_yes_bid else 0.5,
            "spread": best_yes_ask - best_yes_bid,
        }

    # ── Order Placement ─────────────────────────────────────────

    async def place_order(
        self,
        ticker: str,
        side: str,
        action: str,
        price_cents: int,
        count: int,
    ) -> dict:
        """
        Place a limit order on Kalshi.

        Args:
            ticker: Market ticker (e.g., "KXBTC15M-26MAR181715-B74000")
            side: "yes" or "no"
            action: "buy" or "sell"
            price_cents: Price in cents (1-99)
            count: Number of contracts

        Returns:
            Order result dict with order_id and status.
        """
        if not self.api_key_id or not self.private_key_path:
            return {"success": False, "error": "Kalshi API key not configured"}

        session = await self._get_session()
        path = "/trade-api/v2/portfolio/orders"
        auth_headers = self._sign_request("POST", path)

        order = {
            "ticker": ticker,
            "action": action,
            "side": side,
            "count": count,
            "type": "limit",
            "yes_price": price_cents if side == "yes" else None,
            "no_price": price_cents if side == "no" else None,
            "client_order_id": str(uuid.uuid4()),
        }
        # Remove None values
        order = {k: v for k, v in order.items() if v is not None}

        try:
            async with session.post(
                f"{self.base_url}/portfolio/orders",
                json=order,
                headers={**auth_headers, "Content-Type": "application/json"},
            ) as resp:
                result = await resp.json()

                if resp.status == 201:
                    order_obj = result.get("order", result)
                    logger.info(
                        f"Kalshi order placed: {action} {count}x {side} @ {price_cents}¢ "
                        f"on {ticker} → {order_obj.get('status', '?')}"
                    )
                    return {"success": True, "order": order_obj}
                else:
                    logger.error(f"Kalshi order failed ({resp.status}): {result}")
                    return {"success": False, "error": result}

        except Exception as e:
            logger.error(f"Kalshi order error: {e}")
            return {"success": False, "error": str(e)}

    # ── Account ─────────────────────────────────────────────────

    async def get_balance(self) -> float | None:
        """Get account balance (requires auth)."""
        if not self.api_key_id:
            return None

        session = await self._get_session()
        path = "/trade-api/v2/portfolio/balance"
        auth_headers = self._sign_request("GET", path)

        try:
            async with session.get(
                f"{self.base_url}/portfolio/balance",
                headers=auth_headers,
            ) as resp:
                data = await resp.json()
                # Balance is in cents
                balance_cents = data.get("balance", 0)
                return balance_cents / 100.0
        except Exception as e:
            logger.error(f"Balance check failed: {e}")
            return None
