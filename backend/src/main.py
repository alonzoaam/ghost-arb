"""
Phantom Arb — Backend Entry Point

Phase 0: Health check + WebSocket skeleton
TODO Phase 1: Wire up SimulationEngine, broadcast trades via WebSocket
TODO Phase 2: Add market data endpoints (real Kalshi/Polymarket feeds)
TODO Phase 3: Add execution endpoints
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import json

app = FastAPI(title="Phantom Arb", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Next.js dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Health ────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "mode": "paper_trading"}


# ── WebSocket for live trade feed ─────────────────────────────
# TODO Phase 1: Replace with SimulationEngine broadcasting trades
# TODO Phase 2: Add real market data channel
connected_clients: list[WebSocket] = []

@app.websocket("/ws/trades")
async def trade_feed(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    try:
        while True:
            # Keep connection alive, listen for client messages (start/stop/config)
            data = await websocket.receive_text()
            msg = json.loads(data)
            # TODO: Handle commands like {"action": "start"}, {"action": "stop"},
            #       {"action": "toggle_profile", "profile_id": "btc-arb"}
            await websocket.send_json({"type": "ack", "msg": msg})
    except WebSocketDisconnect:
        connected_clients.remove(websocket)


async def broadcast_trade(trade: dict):
    """Send a trade to all connected dashboard clients."""
    for client in connected_clients:
        try:
            await client.send_json(trade)
        except:
            connected_clients.remove(client)


# ── REST endpoints (stubs) ────────────────────────────────────

@app.get("/api/profiles")
async def get_profiles():
    """Return all trader profiles and their current stats."""
    # TODO Phase 1: Return from ProfileManager
    return {"profiles": [], "msg": "Not yet implemented — see DEV_GUIDE.md Phase 1"}


@app.get("/api/trades")
async def get_trades(limit: int = 50):
    """Return recent trades from DB."""
    # TODO Phase 1: Query from PostgreSQL
    return {"trades": [], "msg": "Not yet implemented — see DEV_GUIDE.md Phase 1"}


@app.get("/api/portfolio")
async def get_portfolio():
    """Return overall portfolio stats (balance, P&L, equity curve)."""
    # TODO Phase 1: Aggregate from all profiles
    return {"balance": 10000, "pnl": 0, "mode": "paper"}
