# PHANTOM ARB — Developer Guide

## What Is This?
A portfolio of automated arbitrage traders that operate across prediction markets
(Polymarket, Kalshi, PredictIt). Each "trader profile" targets a different market
niche. A web dashboard shows a live feed of trades, P&L, equity curves, etc.

**Current Mode: PAPER TRADING (simulated money)**
We test with $10,000 fake balance before ever touching real funds.

---

## Architecture (keep it simple)

```
phantom-arb/
├── backend/          # Python (FastAPI + async)
│   └── src/
│       ├── core/
│       │   ├── arbitrage/    # Detection engine, calculator, execution
│       │   └── markets/      # API clients per platform (Kalshi, Poly, etc.)
│       ├── api/              # FastAPI routes + WebSocket server
│       └── db/               # PostgreSQL models, Redis cache
├── frontend/         # Next.js dashboard
│   └── src/
│       ├── components/       # UI pieces (TraderCard, TradeFeed, EquityCurve)
│       ├── pages/            # Routes
│       ├── hooks/            # WebSocket hook, data fetching
│       └── lib/              # Utils, formatting, constants
└── docs/             # Architecture deep dives, API notes
```

---

## Trader Profiles (the portfolio)

Each profile is an independent bot with its own strategy, markets, and risk params.

| ID            | Name              | Markets                  | Risk   | Notes                                    |
|---------------|-------------------|--------------------------|--------|------------------------------------------|
| btc-arb       | BTC Price Arb     | Polymarket, Kalshi       | Medium | BTC hourly/daily price bracket arb       |
| politics-arb  | Political Events  | Polymarket, Kalshi, PI   | High   | Election & legislation outcome gaps      |
| weather-arb   | Weather Markets   | Kalshi                   | Low    | Temp/hurricane mispricing vs NOAA data   |
| crypto-vol    | Crypto Volatility | Polymarket, Kalshi       | High   | ETH/SOL volatility bracket mispricing    |
| sports-arb    | Sports Outcomes   | Kalshi, Polymarket       | Low    | Line movement lag exploitation           |
| fed-rates     | Fed Rate Bets     | Kalshi, Polymarket, CME  | Low    | Rate probability gaps vs FedWatch        |

Adding a new profile = new config entry + optional custom strategy class.

---

## Development Phases

### Phase 1: Paper Trading Simulator ← WE ARE HERE
- [x] Define trader profiles and their params
- [x] Build simulation engine (generates realistic fake trades)
- [x] Dashboard with live feed, equity curves, per-profile stats
- [ ] Persist simulated trades to DB (PostgreSQL)
- [ ] Add configurable risk params per profile (max position, daily loss limit)
- [ ] Run for 1-2 weeks, analyze which profiles perform best

### Phase 2: Real Market Data (still paper trading)
- [ ] Implement Kalshi API client (REST + WebSocket)
- [ ] Implement Polymarket CLOB client (WebSocket)
- [ ] Event matching engine (semantic similarity to pair same events cross-platform)
- [ ] Feed real prices into dashboard but DON'T execute trades
- [ ] Compare: does the sim match reality? Calibrate params

### Phase 3: Live Execution (small money)
- [ ] Execution engine with order placement
- [ ] Pre-trade verification (re-check prices, fees, slippage)
- [ ] Kelly Criterion position sizing
- [ ] Start with $100-500 real money on best-performing profiles
- [ ] Alert system (Telegram/Discord) for high-value opportunities

### Phase 4: Scale & Optimize
- [ ] ML-based event matching (sentence-transformers)
- [ ] Speed optimizations (Rust hot paths, co-located servers)
- [ ] Multi-account management
- [ ] Advanced analytics & reporting

---

## Key Design Decisions

1. **Green = profit, Red = loss** — everywhere, always. Percentages, P&L, win rates.
2. **Paper mode by default** — must explicitly enable live trading with confirmation.
3. **Each profile is independent** — can be toggled on/off, has its own equity curve.
4. **Speed controls** — sim can run at 1x-10x for fast-forward testing.
5. **Minimal deps** — don't over-engineer early. Add complexity only when needed.

---

## Environment Setup

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Start databases
docker-compose up -d  # PostgreSQL + Redis

# Frontend
cd frontend
npm install
npm run dev
```

---

## Important Warnings

- **Resolution risk**: Platforms can resolve the SAME event differently (this happened
  with gov shutdown 2024 — Poly said Yes, Kalshi said No). Never go all-in on cross-
  platform arb.
- **Speed matters**: Arb windows last seconds. 78% of low-volume opportunities failed
  due to execution lag.
- **Fees eat profits**: Combined 5%+ fees mean spreads under 5% are unprofitable.
- **Start small**: Test with $100-500 real money first. Scale only after 30+ days of data.
