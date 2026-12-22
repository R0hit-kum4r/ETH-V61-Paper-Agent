"""Paper-only cycle, feedback capture, and independent forward validation."""
from __future__ import annotations
import json
import math
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CONFIG_PATH = Path(__file__).with_name("config.json")


def completed_snapshot(candles, cutoff):
    """Use only actual closed, contiguous candles ending at the latest close.

    Coinbase can omit old intervals. A gap before a sufficiently long clean
    tail must not stall new scans for days. Existing journal coverage checks
    and shadow.advance still prevent inference across any unresolved gap.
    """
    step = pd.Timedelta(minutes=15)
    frame = candles[candles["time"] < cutoff].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    if frame.empty or frame.iloc[-1]["time"] != cutoff - step:
        print("Data stale/incomplete: no new paper trade.")
        return None
    # Split at the last discontinuity; never pad or forward-fill missing OHLC.
    breaks = frame.index[frame["time"].diff().ne(step)]
    start = int(breaks[-1])
    tail = frame.iloc[start:].copy().reset_index(drop=True)
    if len(tail) < 100:
        print(f"Data gap: only {len(tail)} consecutive closed candles; need 100. No paper trade or outcome inferred.")
        return None
    if start:
        print(f"Historical data gap: using {len(tail)} contiguous closed candles from {tail.iloc[0]['time']} to {tail.iloc[-1]['time']}; no synthetic candles.")
    return tail


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    safety = cfg["immutable_risk_controls"]
    if cfg.get("live_execution") is not False or safety.get("paper_only") is not True or cfg["parameters"]["rr"] != 3:
        raise RuntimeError("Safety stop: V62 is paper-only, fixed RR=3.")
    params = cfg["parameters"]
    import v61_cloud_agent as v61
    from adaptive_v62.notifications import notify_trade, poll_feedback
    from adaptive_v62 import shadow

    try:
        poll_feedback()
    except Exception as exc:
        print(f"Telegram feedback warning: {type(exc).__name__}")

    # Freeze one completed snapshot for both the signal and outcome calculation.
    candles = v61.get_live_candles()
    cutoff = pd.Timestamp.now(tz="UTC").floor("15min")
    candles = completed_snapshot(candles, cutoff)
    if candles is None:
        return
    v61.RR = 3.0
    original_signal = v61.get_v61_live_signal
    max_daily_loss = float(safety["max_daily_loss_r"])
    max_trades = int(safety.get("max_trades_per_day", 0))

    def signal_for_window(window, p):
        previous = v61.get_live_candles
        previous_age = v61.MAX_ZONE_AGE_HOURS
        try:
            v61.get_live_candles = lambda: window.copy()
            v61.MAX_ZONE_AGE_HOURS = float(p["max_zone_age_hours"])
            signal = original_signal()
            side = signal.get("action")
            if side in {"BUY", "SELL"}:
                if side not in p["allowed_sides"]:
                    signal.update(action="HOLD", stop_loss=0.0, take_profit=0.0,
                                  reason="Adaptive side filter")
                else:
                    entry, sl, tp = (float(signal[k]) for k in ("entry", "stop_loss", "take_profit"))
                    if not all(math.isfinite(x) for x in (entry, sl, tp)) or not ((sl < entry < tp) if side == "BUY" else (tp < entry < sl)):
                        signal.update(action="HOLD", stop_loss=0.0, take_profit=0.0,
                                      reason="Invalid rounded risk levels")
            return signal
        finally:
            v61.get_live_candles = previous
            v61.MAX_ZONE_AGE_HOURS = previous_age

    v61.get_live_candles = lambda: candles.copy()

    def guarded_signal():
        signal = signal_for_window(candles, params)
        if signal["action"] not in {"BUY", "SELL"}:
            return signal
        today = pd.Timestamp.now(tz="Asia/Kolkata").date()
        journal = v61.journal
        entries = pd.to_datetime(journal["entry_time"], utc=True, errors="coerce")
        exits = pd.to_datetime(journal["exit_time"], utc=True, errors="coerce")
        opened_today = entries.dt.tz_convert("Asia/Kolkata").dt.date == today
        closed_today = (exits.dt.tz_convert("Asia/Kolkata").dt.date == today) & journal["status"].eq("CLOSED")
        realized = pd.to_numeric(journal.loc[closed_today, "R"], errors="coerce").sum()
        if (max_trades > 0 and int(opened_today.sum()) >= max_trades) or realized <= -max_daily_loss:
            signal.update(action="HOLD", stop_loss=0.0, take_profit=0.0,
                          reason=f"Paper safety guard: daily realized R={realized:.2f}")
        return signal

    observed_signal = {}
    def record_signal():
        sig = guarded_signal()
        observed_signal.update(sig)
        return sig

    v61.get_v61_live_signal = record_signal
    before = set(pd.to_numeric(v61.journal["trade_id"], errors="coerce").dropna().astype(int))
    open_rows = v61.journal[v61.journal["status"].eq("OPEN")]
    if not open_rows.empty and pd.to_datetime(open_rows["entry_time"], utc=True).min() < candles.iloc[0]["time"] - pd.Timedelta(minutes=15):
        print("Open position predates candle coverage; manual review required, no fabricated outcome.")
    else:
        v61.process_paper_cycle()

    current = pd.to_numeric(v61.journal["trade_id"], errors="coerce")
    from adaptive_v62.observations import record_observation
    record_observation(candles, observed_signal, cfg["active_strategy"], v61.journal, before)
    for _, row in v61.journal[current.notna() & ~current.isin(before) & v61.journal["status"].eq("OPEN")].iterrows():
        trade = row.to_dict()
        trade["trade_id"] = int(trade["trade_id"])
        try:
            notify_trade(trade, v61.prepare_indicators(candles))
        except Exception as exc:
            print(f"Trade notification warning for #{trade['trade_id']}: {type(exc).__name__}")

    validation = shadow.load()
    if validation is None:
        from adaptive_v62.learning import main as learn
        learn()
        validation = shadow.load()
    if validation and validation["status"] == "RUNNING":
        shadow.advance(validation, candles, signal_for_window, max_daily_loss)
        shadow.save(validation)

    # Existing 15-minute workflow already has Telegram secrets; no extra secret
    # required for a once-per-IST-day report, even if the learning job is delayed.
    from adaptive_v62.daily_report import maybe_send_report
    try:
        maybe_send_report(v61.journal)
    except Exception as exc:
        print(f"Daily report warning: {type(exc).__name__}")


if __name__ == "__main__":
    main()
