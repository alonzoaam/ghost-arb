"""
BTC 5-Min Arb Bot — Standalone Runner

Quick start:
    cd phantom-arb/backend
    source venv/bin/activate  (or: python -m venv venv && source venv/bin/activate)
    pip install -r requirements.txt
    python -m src.bots.btc_5min.run           # dry-run scan
    python -m src.bots.btc_5min.run --live    # enable live trading (careful!)

Environment variables (set in .env or export):
    POLYMARKET_API_KEY
    POLYMARKET_API_SECRET
    POLYMARKET_PASSPHRASE
    POLYMARKET_PRIVATE_KEY

Without API keys, the bot still works in dry-run mode — it will:
  - Fetch real BTC prices from Binance (no key needed)
  - Fetch real Polymarket markets (public API)
  - Calculate probabilities and edges
  - Log what it WOULD trade (but not execute)
"""

import asyncio
import sys
import os

# Load .env file if present
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), "../../../.env"))
except ImportError:
    pass

from .config import BotConfig
from .bot import BtcArbBot


async def main():
    config = BotConfig.from_env()

    # CLI flag to go live
    if "--live" in sys.argv:
        if not config.polymarket_api_key:
            print("ERROR: Cannot go live without POLYMARKET_API_KEY set")
            print("Set your credentials in .env or environment variables")
            sys.exit(1)
        config.dry_run = False
        print("*** LIVE MODE — Real money will be used! ***")
    else:
        config.dry_run = True

    # Optional: override min edge from CLI
    for arg in sys.argv:
        if arg.startswith("--edge="):
            config.min_edge = float(arg.split("=")[1])

    bot = BtcArbBot(config)

    if "--once" in sys.argv:
        # Single scan mode — useful for testing
        await bot.scan_once()
        await bot.shutdown()
    else:
        # Full loop mode
        await bot.run()


if __name__ == "__main__":
    asyncio.run(main())
