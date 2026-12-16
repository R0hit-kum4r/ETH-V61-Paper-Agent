# ETH Adaptive Agent - Daily Learning Report

- Run time (UTC): 2026-12-16T11:53:17.182745+00:00
- Decision: **COLLECTING_DATA**
- Reason: Need >= 200 closed trades, >= 100 train and >= 50 holdout trades. No automatic promotion on the current small sample.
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
- Candidate testing is a chronological trade-filter replay using features parsed from the journal, not a full candle-level strategy backtest.
- The current journal does not contain candle-by-candle signal features, spread or slippage; these limitations must be addressed before live use.
- The optimizer cannot change RR, sizing, daily loss limits, or enable live execution.

## Best research candidate

- Max zone age: 8.0h
- Allowed sides: BUY, SELL
- Train metrics: {"trades": 41, "wins": 12, "losses": 29, "win_rate": 29.27, "net_r": 7.0, "expectancy_r": 0.1707, "profit_factor": 1.2414, "max_drawdown_r": 6.0}
- Holdout metrics: {"trades": 22, "wins": 4, "losses": 18, "win_rate": 18.18, "net_r": -6.0, "expectancy_r": -0.2727, "profit_factor": 0.6667, "max_drawdown_r": 12.0}

## Baseline by side

- BUY: {"trades": 65, "wins": 12, "losses": 53, "win_rate": 18.46, "net_r": -17.0, "expectancy_r": -0.2615, "profit_factor": 0.6792, "max_drawdown_r": 26.0}
- SELL: {"trades": 51, "wins": 13, "losses": 38, "win_rate": 25.49, "net_r": 1.0, "expectancy_r": 0.0196, "profit_factor": 1.0263, "max_drawdown_r": 16.0}
