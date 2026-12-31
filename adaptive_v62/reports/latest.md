# ETH Adaptive Agent - Daily Learning Report

- Run time (UTC): 2026-12-31T07:05:04.481808+00:00
- Decision: **FORWARD_VALIDATING**
- Reason: Prospective closed trades: baseline 12, candidate 8. Need at least 50 each, 30 days and 200 journal trades; no promotion yet.
- Active strategy: v61-baseline
- Execution mode: **PAPER ONLY**

## Journal baseline

- Closed trades: 128
- Win rate: 21.88%
- Net R: -16.0
- Expectancy: -0.125R/trade
- Profit factor: 0.84
- Max drawdown: 27.0R

## Learning limits

- v61 signal-generation rules remain the baseline; optimizer may only change max zone age and allowed sides.
- Journal trade-filter replay is research only. Promotion requires a frozen prospective candle-level A/B test with at least 30 days, 50 closed trades per arm, and assumed costs.
- The current journal does not contain candle-by-candle signal features, spread or slippage; these limitations must be addressed before live use.
- The optimizer cannot change RR, sizing, daily loss limits, or enable live execution.

## Best research candidate

- Max zone age: 6.0h
- Allowed sides: BUY, SELL
- Train metrics: {"trades": 42, "wins": 14, "losses": 28, "win_rate": 33.33, "net_r": 14.0, "expectancy_r": 0.3333, "profit_factor": 1.5, "max_drawdown_r": 6.0}
- Holdout metrics: {"trades": 21, "wins": 3, "losses": 18, "win_rate": 14.29, "net_r": -9.0, "expectancy_r": -0.4286, "profit_factor": 0.5, "max_drawdown_r": 10.0}

## Prospective candle validation (net of assumed 10 bps round-trip costs)

- {"baseline": {"trades": 12, "wins": 3, "losses": 9, "win_rate": 25.0, "net_r": -4.633, "expectancy_r": -0.386, "profit_factor": 0.6304, "max_drawdown_r": 6.234}, "candidate": {"trades": 8, "wins": 0, "losses": 8, "win_rate": 0.0, "net_r": -11.326, "expectancy_r": -1.4158, "profit_factor": 0.0, "max_drawdown_r": 11.326}, "started_at": "2026-12-17 03:49:56.431072+00:00", "cost_bps_round_trip": 10.0}

## Baseline by side

- BUY: {"trades": 70, "wins": 14, "losses": 56, "win_rate": 20.0, "net_r": -14.0, "expectancy_r": -0.2, "profit_factor": 0.75, "max_drawdown_r": 27.0}
- SELL: {"trades": 58, "wins": 14, "losses": 44, "win_rate": 24.14, "net_r": -2.0, "expectancy_r": -0.0345, "profit_factor": 0.9545, "max_drawdown_r": 16.0}

## Exploratory feature groups (not promotion evidence)

- Zone age (hours):
  - (-0.001, 2.0]: {"trades": 27, "wins": 9, "losses": 18, "win_rate": 33.33, "net_r": 9.0, "expectancy_r": 0.3333, "profit_factor": 1.5, "max_drawdown_r": 3.0}
  - (2.0, 4.0]: {"trades": 20, "wins": 6, "losses": 14, "win_rate": 30.0, "net_r": 4.0, "expectancy_r": 0.2, "profit_factor": 1.2857, "max_drawdown_r": 4.0}
  - (4.0, 8.0]: {"trades": 25, "wins": 2, "losses": 23, "win_rate": 8.0, "net_r": -17.0, "expectancy_r": -0.68, "profit_factor": 0.2609, "max_drawdown_r": 17.0}
  - (8.0, 12.0]: {"trades": 22, "wins": 5, "losses": 17, "win_rate": 22.73, "net_r": -2.0, "expectancy_r": -0.0909, "profit_factor": 0.8824, "max_drawdown_r": 8.0}
  - (12.0, 24.0]: {"trades": 34, "wins": 6, "losses": 28, "win_rate": 17.65, "net_r": -10.0, "expectancy_r": -0.2941, "profit_factor": 0.6429, "max_drawdown_r": 16.0}
- Stop distance (%):
  - (-0.001, 0.25]: {"trades": 42, "wins": 10, "losses": 32, "win_rate": 23.81, "net_r": -2.0, "expectancy_r": -0.0476, "profit_factor": 0.9375, "max_drawdown_r": 17.0}
  - (0.25, 0.5]: {"trades": 38, "wins": 7, "losses": 31, "win_rate": 18.42, "net_r": -10.0, "expectancy_r": -0.2632, "profit_factor": 0.6774, "max_drawdown_r": 15.0}
  - (0.5, 1.0]: {"trades": 33, "wins": 4, "losses": 29, "win_rate": 12.12, "net_r": -17.0, "expectancy_r": -0.5152, "profit_factor": 0.4138, "max_drawdown_r": 18.0}
  - (1.0, 2.0]: {"trades": 15, "wins": 7, "losses": 8, "win_rate": 46.67, "net_r": 13.0, "expectancy_r": 0.8667, "profit_factor": 2.625, "max_drawdown_r": 5.0}
- UTC 00-06: {"trades": 18, "wins": 7, "losses": 11, "win_rate": 38.89, "net_r": 10.0, "expectancy_r": 0.5556, "profit_factor": 1.9091, "max_drawdown_r": 5.0}
- UTC 06-12: {"trades": 25, "wins": 4, "losses": 21, "win_rate": 16.0, "net_r": -9.0, "expectancy_r": -0.36, "profit_factor": 0.5714, "max_drawdown_r": 9.0}
- UTC 12-18: {"trades": 54, "wins": 10, "losses": 44, "win_rate": 18.52, "net_r": -14.0, "expectancy_r": -0.2593, "profit_factor": 0.6818, "max_drawdown_r": 20.0}
- UTC 18-24: {"trades": 31, "wins": 7, "losses": 24, "win_rate": 22.58, "net_r": -3.0, "expectancy_r": -0.0968, "profit_factor": 0.875, "max_drawdown_r": 12.0}
- New trades with point-in-time indicators: 12
  - ema_gap_pct (-inf, -0.5]: {"trades": 1, "wins": 0, "losses": 1, "win_rate": 0.0, "net_r": -1.0, "expectancy_r": -1.0, "profit_factor": 0.0, "max_drawdown_r": 1.0}
  - ema_gap_pct (-0.5, -0.1]: {"trades": 6, "wins": 1, "losses": 5, "win_rate": 16.67, "net_r": -2.0, "expectancy_r": -0.3333, "profit_factor": 0.6, "max_drawdown_r": 3.0}
  - ema_gap_pct (-0.1, 0.1]: {"trades": 2, "wins": 1, "losses": 1, "win_rate": 50.0, "net_r": 2.0, "expectancy_r": 1.0, "profit_factor": 3.0, "max_drawdown_r": 1.0}
  - ema_gap_pct (0.1, 0.5]: {"trades": 3, "wins": 1, "losses": 2, "win_rate": 33.33, "net_r": 1.0, "expectancy_r": 0.3333, "profit_factor": 1.5, "max_drawdown_r": 1.0}
  - atr_pct (0.2, 0.5]: {"trades": 3, "wins": 0, "losses": 3, "win_rate": 0.0, "net_r": -3.0, "expectancy_r": -1.0, "profit_factor": 0.0, "max_drawdown_r": 3.0}
  - atr_pct (0.5, 1.0]: {"trades": 9, "wins": 3, "losses": 6, "win_rate": 33.33, "net_r": 3.0, "expectancy_r": 0.3333, "profit_factor": 1.5, "max_drawdown_r": 2.0}
