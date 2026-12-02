"""Constant-mix rebalancer for the make.fun 24h tokenized-stocks race.

The bot trades four tokenized US stocks/ETFs (NVDAx, QQQx, SPYx, TSLAx)
against USDC, one minute at a time, on 1-minute bars.

Shape of the book
------------------
Equal weight, always: each asset is held at 25% of equity, so the book is
~100% invested from the first tradable bar to the end of the window. After
every bar, any asset whose weight has drifted 10 bps (0.10% of equity, about
$1.00) or more away from its 25% target is traded back to target: the
overweight one is trimmed, the underweight one is topped up. That is the
whole strategy -- a constant-mix portfolio, rebalanced in small slices:

* it harvests the wiggle: trimming what ran up and topping up what lagged
  sells high and buys low inside every swing, instead of chasing it;
* it never lets a position run away: no asset can pass the 50% weight cap,
  and the book stays diversified across all four names;
* it trades often enough to clear the race guardrail (>= 20 trades) with
  tiny orders (~$1-5 each), so the round-trip cost of a rebalance is a few
  cents and the book's drift, not the trading, decides the PnL.

An order only goes out when an asset is actually off target, so a flat
stretch of bars never produces repeat orders. Buys in one reply together
never spend more than the cash on hand; the proceeds of a sell in the same
reply never fund a buy of that reply (the replay settles sells at the same
open, so a buy decided before they land cannot use them).

Determinism
-----------
Pure integer arithmetic, a fixed symbol order, no wall clock, no randomness,
no network, no environment reads. The only inputs are the bars the harness
sends, so the same window always yields the same orders.

Wire protocol
-------------
The harness speaks agent-fun/bars-replay/v1 over stdin/stdout. The vendored
shim in vendor/ owns that wire; this file only decides orders. A buy names
how much USDC to spend, a sell names how much of the asset to give up, and
every order carries a slippage cap measured from the latest close.
"""

import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
)

import makefun_bars

# The four assets this race trades, in the order decisions are made.
SYMBOLS = ("NVDAX", "QQQX", "SPYX", "TSLAX")

# Target weight of each asset, in basis points of equity (10_000 = 100%).
TARGET_BPS = 2500

# Rebalance when an asset's weight is this far from target, in bps of equity.
# 10 bps of ~$1,000 equity is ~$1.00, the minimum order size, so every
# triggered trade is just above the $1 minimum notional.
THRESH_BPS = 10

# Slippage cap on every order, in basis points from the latest close.
# Modelled slippage is 5 bps and a ~$1-5 trade barely moves these pools, so
# 100 bps leaves ample room while still bounding a bad fill.
SLIPPAGE_BPS = 100

# Minimum order size, in quote units: $1 = 1_000_000 micro-USDC.
MIN_NOTIONAL = 1_000_000


def _qty_for_value(state, symbol, value, price):
    """How many base units of ``symbol`` are worth ``value`` quote units."""
    spec = state.symbols[symbol]
    return (
        value
        * 10 ** (spec["qty_scale"] + spec["price_scale"])
        // (price * 10 ** state.hello["capital"]["quote_scale"])
    )


def on_batch(state, batch):
    """Decide the orders for one bar; [] means hold everything as is."""
    # Warm-up bars exist only to build history. Any order decided on one
    # is rejected, so stay quiet.
    if state.warming_up:
        return []

    if state.equity <= 0:
        return []

    orders = []
    cash_left = state.cash

    for symbol in SYMBOLS:
        close = state.close(symbol)
        if close is None:
            continue
        held = state.positions.get(symbol)
        target = state.equity * TARGET_BPS // 10_000

        if held is None or held.qty <= 0:
            # No position yet: open it at the 25% target. This happens once
            # per asset, on the first tradable bar. The weight room caps the
            # buy at the 50% position limit; at a 25% target it never binds,
            # but the cap keeps the order legal even if the target ever grew.
            spend = target
            room = state.weight_room(symbol)
            if spend > room:
                spend = room
            if spend > cash_left:
                spend = cash_left
            if spend < MIN_NOTIONAL:
                continue
            orders.append(
                {
                    "side": "buy",
                    "symbol": symbol,
                    "notional_quote_units": spend,
                    "max_slippage_bps": SLIPPAGE_BPS,
                }
            )
            cash_left -= spend
            continue

        # Where this asset stands, from its live value at the latest close.
        # Deriving it from the live account (rather than from what this bot
        # remembers sending) self-corrects if an order was ever rejected.
        value_now = state.value(symbol, held.qty)
        drift = value_now - target
        if abs(drift) * 10_000 // state.equity < THRESH_BPS:
            continue

        if drift < 0:
            # Underweight: top up to target, spending only cash on hand,
            # and never past the 50% position weight cap.
            spend = -drift
            room = state.weight_room(symbol)
            if spend > room:
                spend = room
            if spend > cash_left:
                spend = cash_left
            if spend < MIN_NOTIONAL:
                continue
            orders.append(
                {
                    "side": "buy",
                    "symbol": symbol,
                    "notional_quote_units": spend,
                    "max_slippage_bps": SLIPPAGE_BPS,
                }
            )
            cash_left -= spend
        else:
            # Overweight: trim back to target.
            qty = _qty_for_value(state, symbol, drift, close)
            if qty > held.qty:
                qty = held.qty
            if qty <= 0:
                continue
            # A sell must be worth at least $1 at the latest close unless
            # it empties the position; a trim never empties it, so enforce it.
            if state.value(symbol, qty) < MIN_NOTIONAL:
                continue
            orders.append(
                {
                    "side": "sell",
                    "symbol": symbol,
                    "qty": qty,
                    "max_slippage_bps": SLIPPAGE_BPS,
                }
            )

    return orders


makefun_bars.run(on_batch)
