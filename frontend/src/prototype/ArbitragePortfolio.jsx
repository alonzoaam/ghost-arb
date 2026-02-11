import { useState, useEffect, useRef, useCallback } from "react";

const TRADER_PROFILES = [
  {
    id: "btc-arb",
    name: "BTC Price Arb",
    description: "Bitcoin price prediction arbitrage between Polymarket & Kalshi",
    markets: ["Polymarket", "Kalshi"],
    asset: "BTC",
    icon: "₿",
    strategy: "Cross-platform price discrepancy on BTC hourly/daily markets",
    avgSpread: 0.032,
    winRate: 0.72,
    avgTradeSize: 150,
    tradeFrequency: 8,
    riskLevel: "Medium",
  },
  {
    id: "politics-arb",
    name: "Political Events",
    description: "Political event arbitrage across prediction markets",
    markets: ["Polymarket", "Kalshi", "PredictIt"],
    asset: "GOV",
    icon: "🏛",
    strategy: "Election, policy & legislation outcome price gaps",
    avgSpread: 0.048,
    winRate: 0.65,
    avgTradeSize: 200,
    tradeFrequency: 3,
    riskLevel: "High",
  },
  {
    id: "weather-arb",
    name: "Weather Markets",
    description: "Weather event arbitrage on temperature/hurricane markets",
    markets: ["Kalshi"],
    asset: "WX",
    icon: "🌀",
    strategy: "Weather derivative mispricing using NOAA data feeds",
    avgSpread: 0.025,
    winRate: 0.78,
    avgTradeSize: 100,
    tradeFrequency: 5,
    riskLevel: "Low",
  },
  {
    id: "crypto-vol",
    name: "Crypto Volatility",
    description: "ETH/SOL volatility event arbitrage",
    markets: ["Polymarket", "Kalshi"],
    asset: "ETH/SOL",
    icon: "◈",
    strategy: "Volatility bracket mispricing on alt-coin price ranges",
    avgSpread: 0.041,
    winRate: 0.68,
    avgTradeSize: 175,
    tradeFrequency: 6,
    riskLevel: "High",
  },
  {
    id: "sports-arb",
    name: "Sports Outcomes",
    description: "Major sports event arbitrage",
    markets: ["Kalshi", "Polymarket"],
    asset: "SPORT",
    icon: "⚡",
    strategy: "Line movement lag between prediction markets & sportsbooks",
    avgSpread: 0.022,
    winRate: 0.81,
    avgTradeSize: 125,
    tradeFrequency: 4,
    riskLevel: "Low",
  },
  {
    id: "fed-rates",
    name: "Fed Rate Bets",
    description: "Interest rate decision arbitrage",
    markets: ["Kalshi", "Polymarket", "CME"],
    asset: "RATES",
    icon: "📊",
    strategy: "Fed funds rate probability gaps vs CME FedWatch tool",
    avgSpread: 0.019,
    winRate: 0.84,
    avgTradeSize: 250,
    tradeFrequency: 2,
    riskLevel: "Low",
  },
];

const TRADE_EVENTS = [
  "BTC > $98k by EOD", "BTC > $100k by Friday", "Fed holds rates March",
  "ETH > $4k by March", "SOL > $200 this week", "Rain in NYC tomorrow",
  "Temp > 60°F in Chicago", "Lakers win tonight", "UFC main event goes distance",
  "Senate passes AI bill", "Gov shutdown before April", "ETH/BTC ratio > 0.04",
  "BTC daily vol > 3%", "NFL draft #1 pick QB", "Hurricane Cat3+ Gulf",
  "CPI > 3.0% next report",
];

function generateTrade(profile, tradeId) {
  const isWin = Math.random() < profile.winRate;
  const spread = profile.avgSpread * (0.5 + Math.random());
  const size = profile.avgTradeSize * (0.6 + Math.random() * 0.8);
  const profit = isWin
    ? size * spread * (0.3 + Math.random() * 0.7)
    : -(size * spread * (0.2 + Math.random() * 0.5));
  const event = TRADE_EVENTS[Math.floor(Math.random() * TRADE_EVENTS.length)];
  const buyPlatform = profile.markets[Math.floor(Math.random() * profile.markets.length)];
  let sellPlatform = profile.markets[Math.floor(Math.random() * profile.markets.length)];
  while (sellPlatform === buyPlatform && profile.markets.length > 1) {
    sellPlatform = profile.markets[Math.floor(Math.random() * profile.markets.length)];
  }
  const buyPrice = 0.3 + Math.random() * 0.4;
  const sellPrice = buyPrice + (isWin ? spread : -spread * 0.3);
  return {
    id: `${profile.id}-${tradeId}-${Date.now()}`,
    profileId: profile.id, profileName: profile.name, icon: profile.icon, event,
    buyPlatform, sellPlatform,
    buyPrice: Math.max(0.01, Math.min(0.99, buyPrice)),
    sellPrice: Math.max(0.01, Math.min(0.99, sellPrice)),
    size: Math.round(size * 100) / 100,
    profit: Math.round(profit * 100) / 100,
    spread: Math.round(spread * 10000) / 100,
    timestamp: new Date(), status: isWin ? "PROFIT" : "LOSS",
  };
}

function StatCard({ label, value, prefix = "", suffix = "", color, small }) {
  return (
    <div style={{
      background: "rgba(255,255,255,0.03)", border: "1px solid rgba(255,255,255,0.06)",
      borderRadius: 8, padding: small ? "10px 14px" : "16px 20px",
    }}>
      <div style={{ fontSize: 10, color: "#555", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 4, fontFamily: "monospace" }}>{label}</div>
      <div style={{ fontSize: small ? 17 : 22, fontWeight: 700, color: color || "#e0e0e0", fontFamily: "monospace" }}>
        {prefix}{typeof value === "number" ? value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : value}{suffix}
      </div>
    </div>
  );
}

function TraderCard({ profile, stats, isActive, onToggle, onSelect, isSelected }) {
  const pnl = stats?.totalPnl || 0;
  const trades = stats?.totalTrades || 0;
  const winRate = trades > 0 ? (stats?.wins || 0) / trades * 100 : 0;
  return (
    <div onClick={onSelect} style={{
      background: isSelected ? "rgba(255,255,255,0.06)" : "rgba(255,255,255,0.02)",
      border: `1px solid ${isSelected ? "rgba(255,255,255,0.15)" : "rgba(255,255,255,0.05)"}`,
      borderLeft: isSelected ? "3px solid #8b8bff" : "3px solid transparent",
      borderRadius: 8, padding: "14px 16px", cursor: "pointer", transition: "all 0.2s ease",
    }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span style={{ fontSize: 20 }}>{profile.icon}</span>
          <div>
            <div style={{ fontWeight: 600, fontSize: 13, color: "#e0e0e0" }}>{profile.name}</div>
            <div style={{ fontSize: 10, color: "#444", marginTop: 2 }}>{profile.markets.join(" × ")}</div>
          </div>
        </div>
        <button onClick={(e) => { e.stopPropagation(); onToggle(); }} style={{
          background: isActive ? "rgba(0,200,100,0.15)" : "rgba(255,255,255,0.05)",
          border: `1px solid ${isActive ? "rgba(0,200,100,0.3)" : "rgba(255,255,255,0.1)"}`,
          color: isActive ? "#00c864" : "#555", borderRadius: 20, padding: "3px 10px",
          fontSize: 10, cursor: "pointer", fontFamily: "monospace", fontWeight: 600,
        }}>{isActive ? "LIVE" : "OFF"}</button>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6 }}>
        {[
          { l: "P&L", v: `${pnl >= 0 ? "+" : ""}${pnl.toFixed(2)}`, c: pnl >= 0 ? "#00c864" : "#ff4444" },
          { l: "Trades", v: trades, c: "#aaa" },
          { l: "Win%", v: `${winRate.toFixed(1)}%`, c: winRate >= 70 ? "#00c864" : winRate >= 50 ? "#ffaa00" : "#ff4444" },
        ].map(({ l, v, c }) => (
          <div key={l}>
            <div style={{ fontSize: 9, color: "#3a3a3a", textTransform: "uppercase", letterSpacing: "0.05em" }}>{l}</div>
            <div style={{ fontSize: 13, fontWeight: 700, color: c, fontFamily: "monospace" }}>{v}</div>
          </div>
        ))}
      </div>
      <div style={{ fontSize: 9, color: "#333", marginTop: 8, borderTop: "1px solid rgba(255,255,255,0.04)", paddingTop: 6 }}>
        <span style={{
          display: "inline-block", padding: "1px 5px", borderRadius: 3, fontSize: 8, fontWeight: 600, marginRight: 6,
          background: profile.riskLevel === "Low" ? "rgba(0,200,100,0.1)" : profile.riskLevel === "Medium" ? "rgba(255,170,0,0.1)" : "rgba(255,68,68,0.1)",
          color: profile.riskLevel === "Low" ? "#00c864" : profile.riskLevel === "Medium" ? "#ffaa00" : "#ff4444",
        }}>{profile.riskLevel.toUpperCase()}</span>
        ~{profile.tradeFrequency}/hr
      </div>
    </div>
  );
}

function EquityCurve({ data, height = 120 }) {
  if (data.length < 2) return <div style={{ height, background: "rgba(255,255,255,0.01)" }} />;
  const min = Math.min(...data), max = Math.max(...data);
  const range = max - min || 1;
  const w = 100, h = height, pad = 4;
  const pts = data.map((v, i) => `${(i / (data.length - 1)) * w},${h - pad - ((v - min) / range) * (h - pad * 2)}`).join(" ");
  const fill = `0,${h} ${pts} ${w},${h}`;
  const up = data[data.length - 1] >= data[0];
  const col = up ? "#00c864" : "#ff4444";
  return (
    <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", height, display: "block" }} preserveAspectRatio="none">
      <defs>
        <linearGradient id="eqGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={col} stopOpacity="0.15" />
          <stop offset="100%" stopColor={col} stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon points={fill} fill="url(#eqGrad)" />
      <polyline points={pts} fill="none" stroke={col} strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function ProfileDetail({ profile, stats }) {
  const pnl = stats?.totalPnl || 0, trades = stats?.totalTrades || 0;
  const wins = stats?.wins || 0, winRate = trades > 0 ? wins / trades * 100 : 0;
  const recent = stats?.trades?.slice(-20) || [];
  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 14 }}>
        <span style={{ fontSize: 28 }}>{profile.icon}</span>
        <div>
          <h3 style={{ margin: 0, color: "#e0e0e0", fontSize: 16, fontWeight: 700 }}>{profile.name}</h3>
          <div style={{ color: "#555", fontSize: 11, marginTop: 2 }}>{profile.description}</div>
        </div>
      </div>
      <div style={{ background: "rgba(255,255,255,0.02)", borderRadius: 6, padding: 12, marginBottom: 14, border: "1px solid rgba(255,255,255,0.04)" }}>
        <div style={{ fontSize: 10, color: "#555", marginBottom: 4, fontFamily: "monospace", textTransform: "uppercase", letterSpacing: "0.05em" }}>Strategy</div>
        <div style={{ fontSize: 12, color: "#999", lineHeight: 1.5 }}>{profile.strategy}</div>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 6, marginBottom: 14 }}>
        <StatCard label="P&L" value={pnl} prefix="$" color={pnl >= 0 ? "#00c864" : "#ff4444"} small />
        <StatCard label="Trades" value={trades} small />
        <StatCard label="Win %" value={winRate.toFixed(1)} suffix="%" color={winRate >= 70 ? "#00c864" : winRate >= 50 ? "#ffaa00" : "#ff4444"} small />
        <StatCard label="Spread" value={(profile.avgSpread * 100).toFixed(1)} suffix="%" small />
      </div>
      <div style={{ marginBottom: 12 }}>
        <div style={{ fontSize: 10, color: "#444", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 6, fontFamily: "monospace" }}>Equity</div>
        <div style={{ background: "rgba(255,255,255,0.02)", borderRadius: 6, border: "1px solid rgba(255,255,255,0.04)", overflow: "hidden" }}>
          <EquityCurve data={stats?.equityCurve || [0]} height={80} />
        </div>
      </div>
      <div>
        <div style={{ fontSize: 10, color: "#444", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 6, fontFamily: "monospace" }}>Recent</div>
        <div style={{ maxHeight: 180, overflowY: "auto" }}>
          {recent.length === 0 ? (
            <div style={{ color: "#2a2a2a", fontSize: 11, padding: 16, textAlign: "center" }}>Activate to begin</div>
          ) : recent.slice().reverse().map(t => (
            <div key={t.id} style={{
              display: "flex", justifyContent: "space-between", padding: "5px 6px",
              borderBottom: "1px solid rgba(255,255,255,0.03)", fontSize: 10, fontFamily: "monospace",
            }}>
              <span style={{ color: "#555", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1 }}>{t.event}</span>
              <span style={{ color: t.profit >= 0 ? "#00c864" : "#ff4444", fontWeight: 600, marginLeft: 8 }}>
                {t.profit >= 0 ? "+" : ""}{t.profit.toFixed(2)}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function ArbitragePortfolio() {
  const [balance, setBalance] = useState(10000);
  const [activeProfiles, setActiveProfiles] = useState({ "btc-arb": true, "weather-arb": true });
  const [selectedProfile, setSelectedProfile] = useState("btc-arb");
  const [profileStats, setProfileStats] = useState({});
  const [allTrades, setAllTrades] = useState([]);
  const [equityCurve, setEquityCurve] = useState([10000]);
  const [isRunning, setIsRunning] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [elapsed, setElapsed] = useState(0);
  const tradeCounter = useRef(0);
  const startBal = 10000;

  const simulateTick = useCallback(() => {
    const activeIds = Object.entries(activeProfiles).filter(([_, v]) => v).map(([k]) => k);
    if (activeIds.length === 0) return;
    activeIds.forEach(id => {
      const profile = TRADER_PROFILES.find(p => p.id === id);
      if (!profile) return;
      if (Math.random() > (profile.tradeFrequency / 60) * speed) return;
      tradeCounter.current += 1;
      const trade = generateTrade(profile, tradeCounter.current);
      setAllTrades(prev => [trade, ...prev].slice(0, 200));
      setBalance(prev => {
        const nb = prev + trade.profit;
        setEquityCurve(ec => [...ec.slice(-300), nb]);
        return nb;
      });
      setProfileStats(prev => {
        const ex = prev[id] || { totalPnl: 0, totalTrades: 0, wins: 0, losses: 0, trades: [], equityCurve: [0] };
        const np = ex.totalPnl + trade.profit;
        return { ...prev, [id]: {
          totalPnl: np, totalTrades: ex.totalTrades + 1,
          wins: ex.wins + (trade.profit >= 0 ? 1 : 0), losses: ex.losses + (trade.profit < 0 ? 1 : 0),
          trades: [...ex.trades, trade].slice(-50), equityCurve: [...ex.equityCurve.slice(-100), np],
        }};
      });
    });
    setElapsed(prev => prev + 1);
  }, [activeProfiles, speed]);

  useEffect(() => {
    if (!isRunning) return;
    const iv = setInterval(simulateTick, 1000 / speed);
    return () => clearInterval(iv);
  }, [isRunning, simulateTick, speed]);

  const totalPnl = balance - startBal;
  const pnlPct = (totalPnl / startBal) * 100;
  const totalTrades = allTrades.length;
  const totalWins = allTrades.filter(t => t.profit >= 0).length;
  const winRate = totalTrades > 0 ? totalWins / totalTrades * 100 : 0;
  const activeCount = Object.values(activeProfiles).filter(Boolean).length;
  const selProf = TRADER_PROFILES.find(p => p.id === selectedProfile);
  const fmt = s => `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m ${s % 60}s`;

  const mono = "ui-monospace, 'Cascadia Code', 'Source Code Pro', Menlo, Consolas, monospace";

  return (
    <div style={{ fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif", background: "#0a0a0b", color: "#e0e0e0", minHeight: "100vh" }}>

      {/* HEADER */}
      <div style={{ borderBottom: "1px solid rgba(255,255,255,0.06)", padding: "14px 20px", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div style={{ fontSize: 12, letterSpacing: "0.12em", fontFamily: mono, color: "#8b8bff", fontWeight: 700 }}>PHANTOM ARB</div>
          <div style={{ width: 1, height: 18, background: "rgba(255,255,255,0.1)" }} />
          <div style={{ fontSize: 10, color: "#444", fontFamily: mono, display: "flex", alignItems: "center", gap: 6 }}>
            <span style={{ width: 6, height: 6, borderRadius: "50%", background: isRunning ? "#00c864" : "#333", boxShadow: isRunning ? "0 0 8px rgba(0,200,100,0.5)" : "none" }} />
            {isRunning ? "SIMULATING" : "PAUSED"} — PAPER MODE
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 3, fontSize: 10, color: "#444", fontFamily: mono }}>
            <span style={{ marginRight: 4 }}>SPD</span>
            {[1, 2, 5, 10].map(s => (
              <button key={s} onClick={() => setSpeed(s)} style={{
                background: speed === s ? "rgba(139,139,255,0.2)" : "rgba(255,255,255,0.03)",
                border: `1px solid ${speed === s ? "rgba(139,139,255,0.3)" : "rgba(255,255,255,0.06)"}`,
                color: speed === s ? "#8b8bff" : "#444", borderRadius: 3, padding: "2px 7px",
                fontSize: 10, cursor: "pointer", fontFamily: mono, fontWeight: 600,
              }}>{s}x</button>
            ))}
          </div>
          <button onClick={() => setIsRunning(!isRunning)} style={{
            background: isRunning ? "rgba(255,68,68,0.15)" : "rgba(0,200,100,0.15)",
            border: `1px solid ${isRunning ? "rgba(255,68,68,0.3)" : "rgba(0,200,100,0.3)"}`,
            color: isRunning ? "#ff4444" : "#00c864", borderRadius: 5, padding: "5px 18px",
            fontSize: 11, cursor: "pointer", fontFamily: mono, fontWeight: 700, letterSpacing: "0.05em",
          }}>{isRunning ? "■ STOP" : "▶ START"}</button>
        </div>
      </div>

      {/* TOP STATS */}
      <div style={{ padding: "14px 20px", display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 10 }}>
        <StatCard label="Balance" value={balance} prefix="$" />
        <StatCard label="Total P&L" value={Math.abs(totalPnl)} prefix={totalPnl >= 0 ? "+$" : "-$"} color={totalPnl >= 0 ? "#00c864" : "#ff4444"} />
        <StatCard label="Return" value={Math.abs(pnlPct).toFixed(2)} prefix={pnlPct >= 0 ? "+" : "-"} suffix="%" color={pnlPct >= 0 ? "#00c864" : "#ff4444"} />
        <StatCard label="Win Rate" value={winRate.toFixed(1)} suffix="%" color={winRate >= 65 ? "#00c864" : "#ffaa00"} />
        <StatCard label="Active" value={`${activeCount}/${TRADER_PROFILES.length}`} />
        <StatCard label="Elapsed" value={fmt(elapsed)} />
      </div>

      {/* EQUITY */}
      <div style={{ padding: "0 20px 14px" }}>
        <div style={{ background: "rgba(255,255,255,0.02)", borderRadius: 8, border: "1px solid rgba(255,255,255,0.04)", overflow: "hidden" }}>
          <div style={{ padding: "8px 12px 2px", display: "flex", justifyContent: "space-between" }}>
            <span style={{ fontSize: 9, color: "#3a3a3a", textTransform: "uppercase", letterSpacing: "0.08em", fontFamily: mono }}>Portfolio Equity</span>
            <span style={{ fontSize: 11, color: totalPnl >= 0 ? "#00c864" : "#ff4444", fontFamily: mono, fontWeight: 600 }}>
              ${balance.toLocaleString(undefined, { minimumFractionDigits: 2 })}
            </span>
          </div>
          <EquityCurve data={equityCurve} height={70} />
        </div>
      </div>

      {/* MAIN 3-COL */}
      <div style={{ padding: "0 20px 20px", display: "grid", gridTemplateColumns: "280px 1fr 320px", gap: 14, minHeight: 460 }}>

        {/* LEFT: PROFILES */}
        <div>
          <div style={{ fontSize: 9, color: "#3a3a3a", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8, fontFamily: mono }}>Trader Profiles</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6, maxHeight: 460, overflowY: "auto" }}>
            {TRADER_PROFILES.map(p => (
              <TraderCard key={p.id} profile={p} stats={profileStats[p.id]}
                isActive={!!activeProfiles[p.id]} onToggle={() => setActiveProfiles(prev => ({ ...prev, [p.id]: !prev[p.id] }))}
                onSelect={() => setSelectedProfile(p.id)} isSelected={selectedProfile === p.id} />
            ))}
          </div>
        </div>

        {/* CENTER: LIVE FEED */}
        <div>
          <div style={{ fontSize: 9, color: "#3a3a3a", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8, fontFamily: mono }}>
            Live Feed — {totalTrades} trades
          </div>
          <div style={{ background: "rgba(255,255,255,0.02)", border: "1px solid rgba(255,255,255,0.05)", borderRadius: 8, overflow: "hidden" }}>
            <div style={{
              display: "grid", gridTemplateColumns: "26px 1fr 90px 65px 55px 70px",
              gap: 6, padding: "7px 10px", borderBottom: "1px solid rgba(255,255,255,0.06)",
              fontSize: 9, color: "#3a3a3a", textTransform: "uppercase", letterSpacing: "0.05em", fontFamily: mono,
            }}>
              <span></span><span>Event</span>
              <span style={{ textAlign: "right" }}>Prices</span>
              <span style={{ textAlign: "right" }}>Size</span>
              <span style={{ textAlign: "right" }}>Sprd</span>
              <span style={{ textAlign: "right" }}>P&L</span>
            </div>
            <div style={{ maxHeight: 420, overflowY: "auto" }}>
              {allTrades.length === 0 ? (
                <div style={{ padding: 40, textAlign: "center", color: "#222", fontSize: 11, fontFamily: mono }}>
                  Press ▶ START to begin simulation
                </div>
              ) : allTrades.slice(0, 60).map((t, i) => (
                <div key={t.id} style={{
                  display: "grid", gridTemplateColumns: "26px 1fr 90px 65px 55px 70px",
                  alignItems: "center", gap: 6, padding: "6px 10px",
                  borderBottom: "1px solid rgba(255,255,255,0.025)",
                  background: i === 0 ? "rgba(139,139,255,0.03)" : "transparent",
                  fontSize: 11, fontFamily: mono,
                }}>
                  <span style={{ fontSize: 14 }}>{t.icon}</span>
                  <div style={{ overflow: "hidden" }}>
                    <div style={{ color: "#999", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", fontSize: 10 }}>{t.event}</div>
                    <div style={{ color: "#333", fontSize: 9 }}>{t.buyPlatform} → {t.sellPlatform}</div>
                  </div>
                  <div style={{ textAlign: "right", fontSize: 10 }}>
                    <span style={{ color: "#555" }}>{t.buyPrice.toFixed(2)}</span>
                    <span style={{ color: "#333", margin: "0 2px" }}>→</span>
                    <span style={{ color: "#666" }}>{t.sellPrice.toFixed(2)}</span>
                  </div>
                  <div style={{ textAlign: "right", color: "#555", fontSize: 10 }}>${t.size.toFixed(0)}</div>
                  <div style={{ textAlign: "right", color: "#444", fontSize: 10 }}>{t.spread}%</div>
                  <div style={{ textAlign: "right", fontWeight: 700, color: t.profit >= 0 ? "#00c864" : "#ff4444", fontSize: 11 }}>
                    {t.profit >= 0 ? "+" : ""}{t.profit.toFixed(2)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* RIGHT: DETAIL */}
        <div>
          <div style={{ fontSize: 9, color: "#3a3a3a", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8, fontFamily: mono }}>Profile Detail</div>
          <div style={{ background: "rgba(255,255,255,0.02)", border: "1px solid rgba(255,255,255,0.05)", borderRadius: 8, padding: 14 }}>
            {selProf && <ProfileDetail profile={selProf} stats={profileStats[selectedProfile]} />}
          </div>
        </div>
      </div>

      {/* FOOTER */}
      <div style={{
        borderTop: "1px solid rgba(255,255,255,0.04)", padding: "10px 20px",
        display: "flex", justifyContent: "space-between", fontSize: 9, color: "#282828", fontFamily: mono,
      }}>
        <span>PAPER TRADING — NO REAL MONEY AT RISK</span>
        <span>Start: $10,000 — {TRADER_PROFILES.length} profiles available</span>
      </div>
    </div>
  );
}
