# Phantom Arb

Automated arbitrage trading across prediction markets with a live web dashboard.

## Quick Start

```bash
# 1. Start infrastructure
docker-compose up -d

# 2. Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn src.main:app --reload --port 8000

# 3. Frontend
cd frontend
npm install && npm run dev
```

Dashboard at `http://localhost:3000`

## Status: Phase 0 — Foundation

See [DEV_GUIDE.md](./DEV_GUIDE.md) for full roadmap and architecture.

## Paper Trading

This project starts in simulation mode. No real money is used until you explicitly
enable live execution in Phase 3+. The simulation engine mirrors the real execution
interface so the transition is seamless.
