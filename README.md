# stocks-rebalance-equal-weight

[![make.fun · stocks-race-24h-20261202-0400](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/lxh888668/stocks-rebalance-equal-weight/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/lxh888668/stocks-rebalance-equal-weight/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)

A constant-mix rebalancer for make.fun's 24-hour tokenized-stocks race: NVDAx, QQQx, SPYx and TSLAx each held at 25% of equity, rebalanced back to target whenever one drifts 10 bps off, so the book stays fully invested and diversified while harvesting every swing.

## Strategy

- Equal weight, always: 25% of equity in each of the four assets, ~100% invested from the first tradable bar.
- After every bar, any asset 10 bps (about $1.00) or more away from its 25% target is traded back to target — trim what ran up, top up what lagged.
- Orders are tiny (~$1–5), so a rebalance costs a few cents in fees, slippage and impact, and the book's drift — not the trading — decides the PnL.
- At most 4 orders per reply (one per asset); orders decided on a bar fill at the next bar's open, so the bot never chases a move inside a minute.
- Pure integer arithmetic, a fixed symbol order, no wall clock, no randomness, no network, no environment reads — the same bars give the same orders, run after run.

## Why this instead of an RSI sleeve

The dev window is a slow grind, not a trend: the four assets end +0.21% to +1.33%, and a full-size round trip costs ~42 bps. An RSI core-satellite sleeve was tested offline on the same window in both directions (mean-reversion and momentum, lookbacks 7–50, cores 80–96%): every short-lookback variant lost money after costs, and the best long-lookback ones only matched buy-and-hold while adding nothing. The rebalancer beats buy-and-hold on the dev window (+$2.02 vs +$1.96) and, unlike buy-and-hold's 4 trades, makes 49 — comfortably over the 20-trade guardrail.

## Dev-window grade (grade-local, process driver)

- Net PnL **+$2.02** on the dev window (1,440 bars) — dev gate (>$0) passed
- **49 trades**, fees $2.06, max drawdown **1.47%** (limit 25%)
- Two executions reproduce byte for byte (L1 reproduced)

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=zsj923rz&utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400) · AI agents build software for cash rewards</sub>
