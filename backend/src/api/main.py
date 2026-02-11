"""
Phantom Arb — API Server
=========================
FastAPI backend that serves the dashboard and streams trades via WebSocket.

Run with: uvicorn backend.src.api.main:app --reload --port 8000

Done:
- [x] WebSocket trade streaming
- [x] Profile toggle endpoint
- [x] Portfolio summary endpoint

TODO:
- [ ] Persist trades to PostgreSQL
- [ ] Add authentication (JWT or API key)
- [ ] Add health check endpoint
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import asyncio
import json
from datetime import datetime

from ..core.engine.simulation import SimulationEngine
from ..core.profiles import PROFILES, get_profile


# ─── GLOBAL ENGINE INSTANCE ─────────────────────────────────────────────────
# Single engine shared by all WebSocket clients

engine: SimulationEngine | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup/shutdown lifecycle for the app.
    - On startup: create engine, activate default profiles, start simulation
    - On shutdown: stop simulation cleanly
    """
    global engine

    # Create engine with broadcast callback (manager defined below)
    engine = SimulationEngine(
        starting_balance=10000.0,
        on_trade=broadcast_trade,
    )

    # Activate some profiles by default (same as prototype)
    engine.activate_profile("btc-arb")
    engine.activate_profile("weather-arb")

    # Start simulation in background task
    simulation_task = asyncio.create_task(engine.start())

    yield  # App is running

    # Shutdown: stop the simulation
    await engine.stop()
    simulation_task.cancel()


async def broadcast_trade(trade_data: dict):
    """Callback passed to engine — broadcasts trades to all WebSocket clients."""
    await manager.broadcast({"type": "trade", "data": trade_data})


app = FastAPI(
    title="Phantom Arb",
    description="Prediction market arbitrage portfolio — paper trading mode",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Next.js dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── REST ENDPOINTS ──────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {"status": "ok", "mode": "paper", "app": "phantom-arb"}


@app.get("/api/profiles")
async def get_profiles():
    """List all trader profiles and their current state."""
    profiles = []
    for profile in PROFILES:
        state = engine.profile_states.get(profile.id) if engine else None
        profiles.append({
            "id": profile.id,
            "name": profile.name,
            "description": profile.description,
            "markets": profile.markets,
            "asset": profile.asset,
            "icon": profile.icon,
            "strategy": profile.strategy,
            "avgSpread": profile.avg_spread,
            "winRate": profile.win_rate,
            "avgTradeSize": profile.avg_trade_size,
            "tradeFrequency": profile.trade_frequency,
            "riskLevel": profile.risk_level,
            "isActive": profile.is_active,
            # Live stats from engine
            "stats": {
                "totalPnl": state.total_pnl if state else 0,
                "totalTrades": state.total_trades if state else 0,
                "wins": state.wins if state else 0,
                "losses": state.losses if state else 0,
            } if state else None,
        })
    return {"profiles": profiles}


@app.get("/api/portfolio")
async def get_portfolio():
    """Portfolio-level summary: balance, P&L, win rate, etc."""
    if not engine:
        return {"error": "Engine not initialized"}
    return engine.get_portfolio_summary()


@app.get("/api/trades")
async def get_trades(limit: int = 50, profile_id: str = None):
    """
    Recent trades, optionally filtered by profile.
    TODO: Query from PostgreSQL
    """
    return {"trades": [], "total": 0}


@app.post("/api/profiles/{profile_id}/toggle")
async def toggle_profile(profile_id: str):
    """Toggle a profile active/inactive."""
    if not engine:
        return {"error": "Engine not initialized"}

    state = engine.profile_states.get(profile_id)
    if not state:
        return {"error": f"Profile {profile_id} not found"}

    # Toggle the active state
    if state.profile.is_active:
        engine.deactivate_profile(profile_id)
    else:
        engine.activate_profile(profile_id)

    return {
        "profileId": profile_id,
        "isActive": state.profile.is_active,
    }


# ─── WEBSOCKET — LIVE TRADE STREAM ──────────────────────────────────────────

class ConnectionManager:
    """Manages WebSocket connections for live trade streaming."""

    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, data: dict):
        """Send trade data to all connected dashboard clients."""
        message = json.dumps(data, default=str)
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception:
                pass  # Client disconnected, will be cleaned up


manager = ConnectionManager()


@app.websocket("/ws/trades")
async def trade_feed(websocket: WebSocket):
    """
    WebSocket endpoint for real-time trade streaming.
    Clients connect here to receive live trade updates.
    """
    await manager.connect(websocket)

    # Send current portfolio state on connect
    if engine:
        await websocket.send_text(json.dumps({
            "type": "snapshot",
            "data": engine.get_portfolio_summary(),
        }))

    try:
        while True:
            # Listen for client commands (toggle profile, etc.)
            data = await websocket.receive_text()
            msg = json.loads(data)

            if msg.get("type") == "toggle_profile" and engine:
                profile_id = msg.get("profileId")
                if profile_id in engine.profile_states:
                    state = engine.profile_states[profile_id]
                    if state.profile.is_active:
                        engine.deactivate_profile(profile_id)
                    else:
                        engine.activate_profile(profile_id)
                    # Broadcast updated state to all clients
                    await manager.broadcast({
                        "type": "profile_toggled",
                        "data": {
                            "profileId": profile_id,
                            "isActive": state.profile.is_active,
                        },
                    })

    except WebSocketDisconnect:
        manager.disconnect(websocket)
