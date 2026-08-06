"""
BTC 5-Min Arb Bot — Probability Engine

The core math. Calculates the "true" probability that BTC will be
above a given strike price in 5 minutes, using a log-normal model.

## How it works

Assumption: short-term BTC returns are approximately normally distributed.
(This is a simplification — fat tails exist — but it's a reasonable
starting point for 5-min windows.)

Given:
    S     = current BTC price
    K     = strike price (from Polymarket market)
    σ     = 5-minute volatility (from recent candle data)
    μ     = drift (assumed ~0 for 5-min windows)

The probability that BTC > K in 5 minutes:

    distance = ln(K/S)           # how far the strike is from current price
    z = (distance - μ) / σ       # standardize to z-score
    P(BTC > K) = 1 - Φ(z)       # Φ = standard normal CDF

If z is very negative (strike well below current price) → P ≈ 1.0
If z is very positive (strike well above current price) → P ≈ 0.0
If z ≈ 0 (strike ≈ current price) → P ≈ 0.50
"""

import math
import logging

logger = logging.getLogger(__name__)


def normal_cdf(x: float) -> float:
    """
    Standard normal CDF using the error function.
    Φ(x) = 0.5 * (1 + erf(x / √2))

    No numpy/scipy needed — math.erf is built in.
    """
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def calculate_probability(
    current_price: float,
    strike_price: float,
    volatility: float,
    drift: float = 0.0,
) -> float:
    """
    Calculate P(BTC > strike in 5 minutes).

    Args:
        current_price: Current BTC spot price (e.g., 67500.0)
        strike_price: The target price from the market (e.g., 67750.0)
        volatility: 5-min return volatility (e.g., 0.002)
        drift: Expected 5-min return (default 0 — no directional bias)

    Returns:
        Probability between 0.0 and 1.0
    """
    if current_price <= 0 or strike_price <= 0:
        raise ValueError("Prices must be positive")

    if volatility <= 0:
        # Zero volatility means price is frozen — deterministic answer
        return 1.0 if current_price > strike_price else 0.0

    # Log-distance from current price to strike
    distance = math.log(strike_price / current_price)

    # Standardize: how many standard deviations away is the strike?
    z_score = (distance - drift) / volatility

    # P(BTC > strike) = P(return > distance) = 1 - Φ(z)
    prob = 1.0 - normal_cdf(z_score)

    logger.debug(
        f"P(BTC > ${strike_price:,.0f}) | "
        f"current=${current_price:,.0f} | "
        f"z={z_score:+.3f} | "
        f"prob={prob:.4f}"
    )

    return prob


def calculate_range_probability(
    current_price: float,
    floor_strike: float,
    cap_strike: float,
    volatility: float,
    drift: float = 0.0,
) -> float:
    """
    Calculate P(floor < BTC < cap) — for Kalshi range/bracket markets.

    This is simply:
        P(BTC > floor) - P(BTC > cap)
      = P(BTC in range)

    Example:
        current_price = $73,950
        floor = $73,900, cap = $74,000 (a $100-wide bracket)
        vol = 0.001

        P(BTC > $73,900) = 0.71
        P(BTC > $74,000) = 0.29
        P(in range)       = 0.71 - 0.29 = 0.42  (42%)
    """
    if floor_strike <= 0 or cap_strike <= 0:
        raise ValueError("Floor and cap must be positive")

    if cap_strike <= floor_strike:
        raise ValueError("Cap must be greater than floor")

    p_above_floor = calculate_probability(current_price, floor_strike, volatility, drift)
    p_above_cap = calculate_probability(current_price, cap_strike, volatility, drift)

    prob = p_above_floor - p_above_cap

    logger.debug(
        f"P(${floor_strike:,.0f} < BTC < ${cap_strike:,.0f}) | "
        f"current=${current_price:,.0f} | "
        f"prob={prob:.4f}"
    )

    return max(0.0, min(1.0, prob))


def calculate_edge(
    true_probability: float,
    market_price: float,
) -> dict:
    """
    Compare our calculated probability to the market's implied probability.

    Args:
        true_probability: Our model's P(BTC > strike) — e.g., 0.62
        market_price: Polymarket YES price — e.g., 0.55 (implies 55%)

    Returns:
        dict with:
            - edge: true_prob - market_price (positive = buy YES)
            - direction: "YES" or "NO"
            - expected_value: edge * bet_amount (per $1 bet)
    """
    edge = true_probability - market_price

    if edge > 0:
        # Market underprices YES — buy YES shares
        direction = "YES"
        # EV per $1: P(win) * payout - P(lose) * cost
        # Payout if YES wins = (1 - market_price) per share
        # Cost = market_price per share
        ev_per_dollar = true_probability * (1.0 - market_price) - (1.0 - true_probability) * market_price
    else:
        # Market overprices YES — buy NO shares (equivalent to selling YES)
        direction = "NO"
        no_price = 1.0 - market_price
        true_no_prob = 1.0 - true_probability
        ev_per_dollar = true_no_prob * (1.0 - no_price) - (1.0 - true_no_prob) * no_price
        edge = -edge  # make positive for display

    return {
        "edge": round(edge, 4),
        "direction": direction,
        "ev_per_dollar": round(ev_per_dollar, 4),
        "true_probability": round(true_probability, 4),
        "market_probability": round(market_price, 4),
    }
