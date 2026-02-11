# Phantom Arb — Frontend

Next.js dashboard for monitoring the arbitrage portfolio.

## Setup

```bash
npx create-next-app@latest . --typescript --tailwind --app --src-dir
npm install
npm run dev
```

## Reference Prototype

`src/prototype/ArbitragePortfolio.jsx` contains a fully working client-side
simulation dashboard. Use this as the reference for:

- UI layout and component structure
- Color scheme (dark theme, green/red P&L)
- Data flow patterns
- What the final product should look and feel like

## Phase 1 Goal

Port the prototype to proper Next.js with:
- [ ] WebSocket connection to backend (ws://localhost:8000/ws/trades)
- [ ] Components split into separate files
- [ ] State management via hooks (no external lib needed yet)
- [ ] Responsive layout

## Architecture

```
src/
├── components/
│   ├── TraderCard.tsx       # Individual profile card with toggle
│   ├── TradeFeed.tsx        # Live scrolling trade feed
│   ├── EquityCurve.tsx      # SVG equity chart
│   ├── StatCard.tsx         # Metric display card
│   └── ProfileDetail.tsx    # Selected profile expanded view
├── hooks/
│   ├── useTradeSocket.ts    # WebSocket connection to backend
│   └── usePortfolio.ts      # Portfolio state management
├── pages/ (or app/)
│   └── index.tsx            # Main dashboard page
└── lib/
    └── api.ts               # REST API client for backend
```
