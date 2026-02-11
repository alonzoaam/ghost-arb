"""
Phantom Arb — Arbitrage Calculator

Core math for detecting and computing arbitrage opportunities.
Pure functions, no side effects — easy to test.

TODO Phase 2: Add real fee structures per platform
TODO Phase 2: Add slippage estimation based on order book depth
TODO Phase 3: Kelly Criterion position sizing
"""

from dataclasses import dataclass


# Platform fee structures (approximate)
# TODO Phase 2: Pull these from platform APIs or config
PLATFORM_FEES = {
    "Polymarket": 0.0001,  # 0.01% — very low
    "Kalshi": 0.012,       # ~1.2% average
    "PredictIt": 0.05,     # 5% on profits + 5% withdrawal
    "CME": 0.002,          # ~0.2% for futures
}


@dataclass
class ArbitrageOpportunity:
    """A detected arbitrage opportunity between two platforms."""
    event: str
    platform_buy: str
    platform_sell: str
    buy_price: float        # Price to buy YES on platform A
    sell_price: float       # Price to buy NO on platform B (= 1 - YES price)
    spread: float           # Raw spread before fees
    profit_after_fees: float
    suggested_size: float
    expected_profit: float


def calculate_spread(yes_price_a: float, no_price_b: float) -> float:
    """
    Pure arbitrage exists when buying YES on platform A + NO on platform B
    costs less than $1.00 combined. The spread is the guaranteed profit.
    
    Example:
        Platform A: YES @ $0.45
        Platform B: NO  @ $0.48  (i.e. YES @ $0.52 on B)
        Combined cost: $0.45 + $0.48 = $0.93
        Spread: $0.07 (7% guaranteed profit)
    """
    combined_cost = yes_price_a + no_price_b
    return 1.0 - combined_cost  # Positive = arbitrage exists


def calculate_profit_after_fees(
    spread: float,
    size: float,
    platform_buy: str,
    platform_sell: str,
) -> float:
    """Calculate actual profit after platform fees."""
    buy_fee = PLATFORM_FEES.get(platform_buy, 0.01)
    sell_fee = PLATFORM_FEES.get(platform_sell, 0.01)
    gross_profit = spread * size
    total_fees = (buy_fee + sell_fee) * size
    return gross_profit - total_fees


def detect_arbitrage(
    event: str,
    yes_price_a: float,
    platform_a: str,
    no_price_b: float,
    platform_b: str,
    min_profit_threshold: float = 0.03,
    max_position_size: float = 500,
) -> ArbitrageOpportunity | None:
    """
    Check if an arbitrage opportunity exists and return it if profitable.
    Returns None if no opportunity or if profit is below threshold.
    """
    spread = calculate_spread(yes_price_a, no_price_b)
    
    if spread <= 0:
        return None
    
    profit = calculate_profit_after_fees(spread, max_position_size, platform_a, platform_b)
    
    if profit / max_position_size < min_profit_threshold:
        return None
    
    return ArbitrageOpportunity(
        event=event,
        platform_buy=platform_a,
        platform_sell=platform_b,
        buy_price=yes_price_a,
        sell_price=no_price_b,
        spread=spread,
        profit_after_fees=profit,
        suggested_size=max_position_size,
        expected_profit=profit,
    )


# TODO Phase 3: Kelly Criterion sizing
# def kelly_size(win_rate: float, avg_win: float, avg_loss: float, bankroll: float) -> float:
#     """Calculate optimal bet size using Kelly Criterion."""
#     b = avg_win / avg_loss  # odds ratio
#     f = (b * win_rate - (1 - win_rate)) / b  # kelly fraction
#     f = max(0, min(f, 0.25))  # cap at 25% of bankroll (quarter-kelly)
#     return bankroll * f
