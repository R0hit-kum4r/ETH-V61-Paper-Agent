# ETH Adaptive V62 — autonomous paper research agent

V62 wraps the unchanged V61 EMA20/EMA50 + FVG/OB signal and paper journal on public Coinbase ETH-USD 15-minute candles. No authenticated exchange endpoint or order placement is used.

## Operation

- GitHub Actions paper cycle is scheduled every 15 minutes, subject to GitHub delays; only completed, fresh, contiguous candles are used.
- Exactly one open main paper trade at a time. The original weekend pause and fixed 1:3 risk/reward remain. No fixed daily trade-count cap; the existing -2R realized daily loss guard remains (India-local exit date).
- Every new main paper trade gets a Telegram chart and optional email. HOLD generates no trade alert.
- Telegram button reactions are encrypted, stored by trade ID and compared against closed trade outcomes in a private daily Telegram summary. Free-text replies and identity never enter GitHub.
- A daily Telegram report is sent on the first successful paper cycle at or after 06:00 IST, covering the prior India-local calendar day. GitHub scheduling and Telegram retries may delay delivery.
- A public-market-only observation ledger captures decisions, signals, EMA gap, ATR, zone age, stop distance, and UTC session. The daily learner reports historical performance by those features where available.
- The original journal is appended; the original V61 module is untouched.

## Autonomous strategy research and validation

The daily learner ranks simple candidate filters (zone age and allowed sides) using historical training trades. The historical holdout is descriptive only; it cannot promote a strategy. The top differing candidate is frozen before prospective testing.

A separate silent A/B shadow ledger evaluates the current and candidate strategies independently against the same new completed candles, with the same signal function, single-position and daily-loss constraints. Exits check stop before target and account for adverse stop gaps. The shadow models an illustrative 10 bps round-trip execution cost; actual exchange costs and fills can differ. Missing candle sequences invalidate the candidate test instead of fabricating outcomes.

Promotion to **paper only** requires at least 200 closed journal trades, 100 training trades, 30 elapsed prospective days and 50 net-cost closed trades per arm, positive candidate net R, better net R and expectancy than current strategy, minimum PF 1.1 and bounded drawdown. A rejected candidate is not immediately retried; a new candidate needs new journal evidence. A post-promotion rollback is retained. Human feedback is diagnostic only and cannot override those gates. V61 parameters remain recoverable and real money execution is permanently disabled.

The historical workflow separately replays the fixed V61 baseline and, when available, the current candidate on the preceding market period as a research stress test. This historical simulator has separate execution assumptions, excludes costs, and cannot authorize promotion. This is not a guarantee of profitability.

## Workflows

- **ETH Adaptive V62 Paper Agent**: scheduled and manual (Telegram connectivity-test option).
- **ETH Adaptive V62 Daily Learning**: daily at 06:00 IST; updates research and validation.
- **ETH V61 Historical Paper Backtest**: manual, default 19 Feb 2024 through 19 Feb 2026 inclusive; artifacts include candidate comparison, if available.

All writers share the same GitHub concurrency group. GitHub Actions needs Contents write access; notifications only use the previously configured Telegram and optional SMTP secrets. See NOTIFICATIONS_SETUP.md.

## Local checks

Python 3.12:

```bash
python -m pip install -r requirements.txt
python tests/test_config_safety.py
python -m unittest discover -s tests -p 'test_*.py'
```

Tests mock the market and Telegram: they do not send messages or place real orders. Running `python -m adaptive_v62.runner` is an actual public-market paper cycle and may send configured alerts; `python -m adaptive_v62.learning` runs research only.
