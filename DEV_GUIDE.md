# Phantom Arb — Development Guide

> This file is the source of truth for Claude Code (or any dev) working on this project.
> Build incrementally. Each phase should be fully working before moving to the next.

## Project Vision
A portfolio of automated arbitrage traders operating across prediction markets
(Polymarket, Kalshi, PredictIt, etc.) with a web dashboard for monitoring.
Starts in PAPER TRADING mode with simulated money — no real funds until validated.

---

## Architecture Overview

```
phantom-arb/
├── backend/          # Python (FastAPI + async)
│   └── src/
│       ├── core/
│       │   ├── arbitrage/    # Detection + calculation logic
│       │   ├── markets/      # API clients per platform
│       │   └── engine/       # Simulation engine + execution orchestrator
│       ├── api/              # FastAPI routes + WebSocket server
│       ├── db/               # PostgreSQL models + migrations
│       └── utils/            # Logging, config, helpers
├── frontend/         # Next.js dashboard
│   └── src/
│       ├── components/       # UI components (TraderCard, TradeFeed, etc.)
│       ├── hooks/            # WebSocket + data hooks
│       ├── pages/            # Route pages
│       └── lib/              # Utilities, API client
├── docs/             # Architecture docs, API specs
├── docker-compose.yml
├── DEV_GUIDE.md      # ← YOU ARE HERE
└── README.md
```

---

## Trader Profiles (The Portfolio)

Each "trader" is an independent bot with its own strategy, markets, and risk params.
They all report to the central dashboard.

| ID            | Name              | Markets                    | Strategy                                      | Risk   |
|---------------|-------------------|----------------------------|-----------------------------------------------|--------|
| btc-arb       | BTC Price Arb     | Polymarket, Kalshi         | Cross-platform BTC price prediction spreads   | Medium |
| politics-arb  | Political Events  | Polymarket, Kalshi, PredictIt | Election/legislation outcome gaps          | High   |
| weather-arb   | Weather Markets   | Kalshi                     | Weather derivative mispricing via NOAA        | Low    |
| crypto-vol    | Crypto Volatility | Polymarket, Kalshi         | ETH/SOL volatility bracket mispricing         | High   |
| sports-arb    | Sports Outcomes   | Kalshi, Polymarket         | Line movement lag exploitation                | Low    |
| fed-rates     | Fed Rate Bets     | Kalshi, Polymarket, CME    | Fed funds rate probability gaps               | Low    |

New profiles can be added by implementing the TraderProfile interface.

---

## Development Phases

### Phase 0: Foundation (START HERE)
- [ ] Set up Python backend with FastAPI skeleton
- [ ] Set up Next.js frontend skeleton
- [ ] Docker Compose for PostgreSQL + Redis
- [ ] Environment config (.env template)
- [ ] Basic health check endpoints
- **Goal**: `docker-compose up` starts everything, frontend shows "connected"

### Phase 1: Paper Trading Simulation Engine
- [ ] Implement SimulationEngine class that generates fake trades
- [ ] Each TraderProfile runs independently with configurable params
- [ ] WebSocket server pushes trades to frontend in real-time
- [ ] Frontend dashboard displays live trade feed + equity curve
- [ ] Track balance, P&L, win rate per profile and overall
- **Goal**: Hit "Start" on dashboard, watch fake trades roll in with green/red P&L

### Phase 2: Real Market Data (Read-Only)
- [ ] Implement Kalshi API client (REST, read-only first)
- [ ] Implement Polymarket CLOB client (WebSocket preferred)
- [ ] Event matching system (fuzzy + semantic matching)
- [ ] Real-time spread detection — display on dashboard but DON'T execute
- **Goal**: Dashboard shows REAL arbitrage opportunities with calculated spreads

### Phase 3: Execution Engine
- [ ] Order placement via Kalshi API
- [ ] Order placement via Polymarket CLOB
- [ ] Position sizing (Kelly Criterion)
- [ ] Risk management: max exposure, daily loss limits, min profit threshold
- [ ] Manual approval mode before full automation
- **Goal**: Can execute a real trade with one click from dashboard

### Phase 4: Full Automation
- [ ] Auto-execution with configurable thresholds per profile
- [ ] Profit re-checks before execution (stale price protection)
- [ ] Alert system (email/push for high-value opportunities)
- [ ] Historical analytics page
- **Goal**: Set it and forget it (with monitoring)

### Phase 5: ML Enhancement (Future)
- [ ] Historical data collection pipeline
- [ ] Sentiment analysis from news/social
- [ ] Directional prediction models
- [ ] Confidence scoring for trade filtering
- **Goal**: Smarter trade selection beyond pure arbitrage

---

## Key Technical Decisions

- **Backend**: Python 3.11+ with FastAPI (async native, great for concurrent API calls)
- **Frontend**: Next.js with React (familiar stack, SSR for dashboard)
- **Database**: PostgreSQL (trades, positions, history) + Redis (real-time cache, pub/sub)
- **Communication**: WebSocket for live feed, REST for CRUD
- **Paper trading first**: Simulation engine mirrors real engine interface exactly,
  so switching from paper → live is just swapping the execution backend

## UI Design Notes

- Dark theme (terminal aesthetic, black background)
- Green (#00c864) for profits/gains, Red (#ff4444) for losses
- Monospace font for all numerical data
- Left panel: trader profile cards with toggle on/off
- Center: live trade feed (scrolling)
- Right: selected profile detail view
- Top: portfolio-level stats (balance, P&L, return %, win rate)
- Equity curve chart below stats

## Important Warnings

- Resolution risk: platforms can resolve the same event differently (see Polymarket vs Kalshi gov shutdown incident)
- Speed matters: arb windows close in seconds
- Fees: combined 5%+ means spreads under 5% are unprofitable
- Start with $100-500 max when going live
- Always keep manual override capability
