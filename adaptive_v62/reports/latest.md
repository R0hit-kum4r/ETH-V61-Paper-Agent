# ETH Adaptive Agent - Daily Learning Report

- Run time (UTC): 2026-12-12T15:00:23.069823+00:00
- Decision: **COLLECTING_DATA**
- Reason: Need >= 200 closed trades, >= 100 train and >= 50 holdout trades. No automatic promotion on the current small sample.
- Active strategy: v61-baseline
- Execution mode: **PAPER ONLY**

## Journal baseline

- Closed trades: 114
- Win rate: 21.93%
- Net R: -14.0
- Expectancy: -0.1228R/trade
- Profit factor: 0.8427
- Max drawdown: 26.0R

## Learning limits

- v61 signal-generation rules remain the baseline; optimizer may only change max zone age and allowed sides.
- Candidate testing is a chronological trade-filter replay using features parsed from the journal, not a full candle-level strategy backtest.
- The current journal does not contain candle-by-candle signal features, spread or slippage; these limitations must be addressed before live use.
- The optimizer cannot change RR, sizing, daily loss limits, or enable live execution.

## Best research candidate

- Max zone age: 12.0h
- Allowed sides: BUY, SELL
- Train metrics: {"trades": 55, "wins": 15, "losses": 40, "win_rate": 27.27, "net_r": 5.0, "expectancy_r": 0.0909, "profit_factor": 1.125, "max_drawdown_r": 10.0}
- Holdout metrics: {"trades": 27, "wins": 5, "losses": 22, "win_rate": 18.52, "net_r": -7.0, "expectancy_r": -0.2593, "profit_factor": 0.6818, "max_drawdown_r": 12.0}

## Baseline by side

- BUY: {"trades": 63, "wins": 12, "losses": 51, "win_rate": 19.05, "net_r": -15.0, "expectancy_r": -0.2381, "profit_factor": 0.7059, "max_drawdown_r": 24.0}
- SELL: {"trades": 51, "wins": 13, "losses": 38, "win_rate": 25.49, "net_r": 1.0, "expectancy_r": 0.0196, "profit_factor": 1.0263, "max_drawdown_r": 16.0}
