"""Prospective, candle-by-candle A/B paper validation on unseen market data.

A candidate is frozen before any validation candle. Both arms see identical
completed candles, the same V61 signal code and daily/session risk controls.
No shadow trade sends alerts or modifies the real paper journal.
"""
from __future__ import annotations
import json
from pathlib import Path
import pandas as pd

FILE = Path(__file__).with_name("validation.json")
STEP = pd.Timedelta(minutes=15)


def load():
    return json.loads(FILE.read_text()) if FILE.exists() else None


def save(state):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, allow_nan=False) + "\n")
    tmp.replace(FILE)


def initialize(candidate, baseline, now, cost_bps=10.0):
    # Only candles whose open time is strictly after selection are eligible.
    return {"status": "RUNNING", "started_at": str(now),
            "last_candle": None, "gap_count": 0, "cost_bps_round_trip": cost_bps,
            "baseline": {"params": baseline, "open": None, "closed": []},
            "candidate": {"params": candidate, "open": None, "closed": []}}


def close_or_open(arm, candle, signal_fn, max_daily_loss, cost_bps):
    now = pd.Timestamp(candle["time"])
    trade = arm["open"]
    if trade is not None:
        side = trade["side"]
        sl, tp = trade["stop_loss"], trade["take_profit"]
        stop_hit = candle["low"] <= sl if side == "BUY" else candle["high"] >= sl
        target_hit = candle["high"] >= tp if side == "BUY" else candle["low"] <= tp
        if stop_hit or target_hit:
            # Gap-through stops are filled at the worse opening price.
            exit_price = (min(sl, float(candle["open"])) if side == "BUY" else max(sl, float(candle["open"]))) if stop_hit else tp
            risk = abs(trade["entry"] - sl)
            gross_r = (exit_price - trade["entry"]) / risk * (1 if side == "BUY" else -1)
            costs_r = (trade["entry"] + exit_price) * (cost_bps / 2 / 10000) / risk
            trade.update(exit_time=str(now), gross_r=gross_r, R=gross_r-costs_r)
            arm["closed"].append(trade)
            arm["open"] = None
        else:
            return
    date = now.tz_convert("Asia/Kolkata").date()
    # Same -2R gross paper exit-day loss guard as the main runner.
    realized = sum(t["gross_r"] for t in arm["closed"] if pd.Timestamp(t["exit_time"]).tz_convert("Asia/Kolkata").date() == date)
    if realized <= -max_daily_loss:
        return
    sig = signal_fn(arm["params"])
    side = sig.get("action")
    if side not in arm["params"]["allowed_sides"]:
        return
    entry, sl, tp = (float(sig[k]) for k in ("entry", "stop_loss", "take_profit"))
    if not ((sl < entry < tp) if side == "BUY" else (tp < entry < sl)):
        return
    arm["open"] = {"entry_time": str(now), "side": side, "entry": entry, "stop_loss": sl, "take_profit": tp}


def advance(state, candles, signal_for_window, max_daily_loss):
    if not state or state["status"] != "RUNNING":
        return
    frame = candles.sort_values("time").drop_duplicates("time").reset_index(drop=True)
    last = pd.Timestamp(state["last_candle"]) if state["last_candle"] else None
    if last is None:
        last = pd.Timestamp(state["started_at"]).floor("15min")
    for i, candle in frame.iterrows():
        t = pd.Timestamp(candle["time"])
        if t <= last:
            continue
        if t != last + STEP or i < 99:
            # Do not fabricate outcomes or silently pass over missing data.
            state["gap_count"] += 1
            state["status"] = "INVALID_DATA_GAP"
            return
        window = frame.iloc[max(0, i-349):i+1].copy().reset_index(drop=True)
        for name in ("baseline", "candidate"):
            close_or_open(state[name], candle, lambda p: signal_for_window(window, p),
                          max_daily_loss, state["cost_bps_round_trip"])
        state["last_candle"] = str(t)
        last = t
