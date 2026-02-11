# Frontend — Dashboard Implementation Notes

## Stack
- Next.js 14+ (App Router)
- No heavy UI libraries — keep it custom and lightweight
- WebSocket connection to backend for real-time trades

## Design Rules
- **Dark theme**: background #0a0a0b, text #e0e0e0
- **Green (#00c864)**: profits, positive %, wins
- **Red (#ff4444)**: losses, negative %, losses
- **Purple accent (#8b8bff)**: branding, selected states
- **Monospace font** for all numbers and data
- Minimal, terminal-inspired aesthetic

## Key Components to Build

### TraderCard
- Shows profile icon, name, markets
- Toggle button (LIVE/OFF)
- Mini stats: P&L, trades, win%
- Risk level badge
- Click to select → shows detail panel

### TradeFeed
- Scrolling list of recent trades
- Columns: icon, event, prices, size, spread, P&L
- New trades highlight briefly
- Color-coded P&L column

### EquityCurve
- SVG polyline chart
- Green fill gradient when up, red when down
- Used for both portfolio-level and per-profile views

### ProfileDetail
- Strategy description
- 4-stat grid (P&L, trades, win%, avg spread)
- Per-profile equity curve
- Recent trades list

### Header
- App name "PHANTOM ARB"
- Status indicator (simulating/paused, paper mode)
- Speed controls (1x, 2x, 5x, 10x)
- Start/Stop button

### Top Stats Bar
- Balance, Total P&L, Return %, Win Rate, Active Bots, Elapsed Time

## WebSocket Integration
```js
// Connect to backend trade stream
const ws = new WebSocket('ws://localhost:8000/ws/trades');
ws.onmessage = (event) => {
  const trade = JSON.parse(event.data);
  // Update state...
};
```

## File Structure
```
frontend/src/
├── app/
│   ├── layout.tsx
│   └── page.tsx          # Main dashboard
├── components/
│   ├── TraderCard.tsx
│   ├── TradeFeed.tsx
│   ├── EquityCurve.tsx
│   ├── ProfileDetail.tsx
│   ├── StatCard.tsx
│   └── Header.tsx
├── hooks/
│   └── useTradeStream.ts # WebSocket hook
└── lib/
    ├── types.ts          # TypeScript interfaces
    └── constants.ts      # Colors, profile data
```

## Note
The React artifact (arbitrage-dashboard.jsx) in the chat has a working
standalone version of the dashboard with the simulation engine built in.
Use it as reference for the component structure and styling, but the
production version should:
1. Get data from the backend WebSocket (not simulate locally)
2. Use proper Next.js routing and SSR where appropriate
3. Split into proper component files
