# ETH Adaptive V62 — Paper Only

V62 adds a conservative adaptive research layer around the existing frozen v61 Coinbase ETH-USD 15-minute strategy.

## Safety

- **Paper trading only.** `adaptive_v62/config.json` must keep `live_execution: false`.
- No exchange order-placement code or private API keys are used.
- RR is pinned at 3.0. The learner cannot change RR, sizing, daily loss limits, or turn on live execution.
- Initial hard limits: 2 paper entries per India-local calendar day and -2R realized daily loss.
- The original `v61_cloud_agent.py` is retained unchanged as the strategy baseline.
- The original journal `v61_paper_journal.csv` is retained and appended by the paper agent.

## Repository layout

```text
v61_cloud_agent.py                 # frozen v61 signal + paper journal engine
v61_paper_journal.csv              # historical baseline and ongoing paper journal
adaptive_v62/
  config.json                      # validated paper parameters and safety controls
  runner.py                        # invokes v61 with adaptive paper-only filters
  learning.py                      # daily journal analysis / candidate gate / rollback
  state.json                       # generated persistent learner state
  reports/latest.md                # generated daily learning report
.github/workflows/
  paper_agent.yml                  # 15-minute paper cycle
  adaptive_learning.yml            # daily learner
```

## Data source

The preserved v61 agent fetches public Coinbase Exchange ETH-USD candles at 15-minute granularity. It uses no authenticated trading endpoint. The data provider is therefore Coinbase public market data; no user API key is needed.

## Run locally

Python 3.12 recommended:

```bash
python -m pip install -r requirements.txt
python -m adaptive_v62.runner
python -m adaptive_v62.learning
```

The runner and learner are separate processes. The paper runner appends trades to the existing CSV. The learner reads closed journal rows and writes a research report plus versioned configuration state.

## Current learning scope and limitations

The learner currently tests only two simple journal-derived filters:

1. maximum zone age (parsed from the v61 `reason` field);
2. allowed side (BUY, SELL, or both).

It uses chronological 70/30 train/holdout splits, minimum sample gates, holdout expectancy/PF/drawdown checks, and a post-promotion rollback check.

**This is not a full candle-level walk-forward backtest or a predictive ML model.** The historical journal contains only signal/entry/exit summary fields and a text reason; it does not contain the full candle sequence, zone boundaries, ATR/EMA snapshots, spread, fees, or slippage. A filtered replay can be biased because it selects from already-generated trades. Therefore the current promotion gates are deliberately high, and the existing 111-trade sample cannot meet the 200-trade total threshold. The expected initial learner decision is `COLLECTING_DATA`, not an automatic strategy change.

Before trusting any adaptive edge, extend the journal with point-in-time candle features and realistic fee/slippage data, then implement a candle-level replay using exactly the same signal logic without look-ahead. Treat candidate improvements as hypotheses until independently validated.

## GitHub Actions

The workflows are configured for the `adaptive-v62` branch. GitHub scheduled workflows run from the repository's default branch, so merge this branch into `main` before relying on cron schedules. The 15-minute paper runner and daily learning job commit their CSV/state/report outputs back to `adaptive-v62`.

Set repository Actions permissions to **Read and write** so the workflows can commit. No exchange secrets are required. Optional Telegram trade alerts and Gmail SMTP email alerts are supported by the 15-minute paper workflow. Configure the repository Actions secrets listed in `NOTIFICATIONS_SETUP.md`. Alerts include an ETH-USD 15-minute chart snapshot with entry, stop-loss and take-profit levels; Telegram reactions stay in the Telegram chat and are not written to this public repository.

## What this version does not do

- No real-money orders.
- No exchange account connection.
- No automatic code rewriting.
- No unrestricted hyperparameter search.
- No guaranteed profitable strategy.
