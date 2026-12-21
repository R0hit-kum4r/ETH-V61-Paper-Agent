# ETH Adaptive Agent - Daily Learning Report

- Run time (UTC): 2026-12-21T06:03:50.072968+00:00
- Decision: **FORWARD_VALIDATING**
- Reason: Prospective closed trades: baseline 0, candidate 0. Need at least 50 each, 30 days and 200 journal trades; no promotion yet.
- Active strategy: v61-baseline
- Execution mode: **PAPER ONLY**

## Journal baseline

- Closed trades: 116
- Win rate: 21.55%
- Net R: -16.0
- Expectancy: -0.1379R/trade
- Profit factor: 0.8242
- Max drawdown: 26.0R

## Learning limits

- v61 signal-generation rules remain the baseline; optimizer may only change max zone age and allowed sides.
- Journal trade-filter replay is research only. Promotion requires a frozen prospective candle-level A/B test with at least 30 days, 50 closed trades per arm, and assumed costs.
- The current journal does not contain candle-by-candle signal features, spread or slippage; these limitations must be addressed before live use.
- The optimizer cannot change RR, sizing, daily loss limits, or enable live execution.

## Best research candidate

- Max zone age: 8.0h
- Allowed sides: BUY, SELL
- Train metrics: {"trades": 41, "wins": 12, "losses": 29, "win_rate": 29.27, "net_r": 7.0, "expectancy_r": 0.1707, "profit_factor": 1.2414, "max_drawdown_r": 6.0}
- Holdout metrics: {"trades": 22, "wins": 4, "losses": 18, "win_rate": 18.18, "net_r": -6.0, "expectancy_r": -0.2727, "profit_factor": 0.6667, "max_drawdown_r": 12.0}

## Prospective candle validation (net of assumed 10 bps round-trip costs)

- {"baseline": {"trades": 0, "wins": 0, "losses": 0, "win_rate": 0.0, "net_r": 0.0, "expectancy_r": 0.0, "profit_factor": 0.0, "max_drawdown_r": 0.0}, "candidate": {"trades": 0, "wins": 0, "losses": 0, "win_rate": 0.0, "net_r": 0.0, "expectancy_r": 0.0, "profit_factor": 0.0, "max_drawdown_r": 0.0}, "started_at": "2026-12-17 03:49:56.431072+00:00", "cost_bps_round_trip": 10.0}

## Baseline by side

- BUY: {"trades": 65, "wins": 12, "losses": 53, "win_rate": 18.46, "net_r": -17.0, "expectancy_r": -0.2615, "profit_factor": 0.6792, "max_drawdown_r": 26.0}
- SELL: {"trades": 51, "wins": 13, "losses": 38, "win_rate": 25.49, "net_r": 1.0, "expectancy_r": 0.0196, "profit_factor": 1.0263, "max_drawdown_r": 16.0}

## Exploratory feature groups (not promotion evidence)

- Zone age (hours):
  - (-0.001, 2.0]: {"trades": 26, "wins": 9, "losses": 17, "win_rate": 34.62, "net_r": 10.0, "expectancy_r": 0.3846, "profit_factor": 1.5882, "max_drawdown_r": 3.0}
  - (2.0, 4.0]: {"trades": 16, "wins": 5, "losses": 11, "win_rate": 31.25, "net_r": 4.0, "expectancy_r": 0.25, "profit_factor": 1.3636, "max_drawdown_r": 3.0}
  - (4.0, 8.0]: {"trades": 21, "wins": 2, "losses": 19, "win_rate": 9.52, "net_r": -13.0, "expectancy_r": -0.619, "profit_factor": 0.3158, "max_drawdown_r": 13.0}
  - (8.0, 12.0]: {"trades": 20, "wins": 4, "losses": 16, "win_rate": 20.0, "net_r": -4.0, "expectancy_r": -0.2, "profit_factor": 0.75, "max_drawdown_r": 8.0}
  - (12.0, 24.0]: {"trades": 33, "wins": 5, "losses": 28, "win_rate": 15.15, "net_r": -13.0, "expectancy_r": -0.3939, "profit_factor": 0.5357, "max_drawdown_r": 16.0}
- Stop distance (%):
  - (-0.001, 0.25]: {"trades": 39, "wins": 9, "losses": 30, "win_rate": 23.08, "net_r": -3.0, "expectancy_r": -0.0769, "profit_factor": 0.9, "max_drawdown_r": 17.0}
  - (0.25, 0.5]: {"trades": 35, "wins": 7, "losses": 28, "win_rate": 20.0, "net_r": -7.0, "expectancy_r": -0.2, "profit_factor": 0.75, "max_drawdown_r": 15.0}
  - (0.5, 1.0]: {"trades": 28, "wins": 3, "losses": 25, "win_rate": 10.71, "net_r": -16.0, "expectancy_r": -0.5714, "profit_factor": 0.36, "max_drawdown_r": 18.0}
  - (1.0, 2.0]: {"trades": 14, "wins": 6, "losses": 8, "win_rate": 42.86, "net_r": 10.0, "expectancy_r": 0.7143, "profit_factor": 2.25, "max_drawdown_r": 5.0}
- UTC 00-06: {"trades": 16, "wins": 6, "losses": 10, "win_rate": 37.5, "net_r": 8.0, "expectancy_r": 0.5, "profit_factor": 1.8, "max_drawdown_r": 5.0}
- UTC 06-12: {"trades": 25, "wins": 4, "losses": 21, "win_rate": 16.0, "net_r": -9.0, "expectancy_r": -0.36, "profit_factor": 0.5714, "max_drawdown_r": 9.0}
- UTC 12-18: {"trades": 47, "wins": 9, "losses": 38, "win_rate": 19.15, "net_r": -11.0, "expectancy_r": -0.234, "profit_factor": 0.7105, "max_drawdown_r": 20.0}
- UTC 18-24: {"trades": 28, "wins": 6, "losses": 22, "win_rate": 21.43, "net_r": -4.0, "expectancy_r": -0.1429, "profit_factor": 0.8182, "max_drawdown_r": 12.0}
- New trades with point-in-time indicators: 0
