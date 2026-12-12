"""Run frozen v61 signal logic with adaptive paper-only filters and hard daily limits."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CONFIG_PATH = Path(__file__).with_name("config.json")


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    safety = cfg.get("immutable_risk_controls", {})
    if cfg.get("live_execution") is not False or safety.get("paper_only") is not True:
        raise RuntimeError("Safety stop: v62 is paper-only; live execution must remain disabled.")
    params = cfg["parameters"]
    import v61_cloud_agent as v61
    from adaptive_v62.notifications import notify_trade, poll_feedback

    # Collect reactions to earlier Telegram alerts on every 15-minute cycle.
    try:
        poll_feedback()
    except Exception as exc:
        print(f"Telegram feedback polling warning: {exc}")

    v61.RR = 3.0
    v61.MAX_ZONE_AGE_HOURS = float(params["max_zone_age_hours"])
    original_signal = v61.get_v61_live_signal
    allowed = set(params.get("allowed_sides", ["BUY", "SELL"]))
    max_age = float(params["max_zone_age_hours"])
    max_trades = int(safety.get("max_trades_per_day", 0))
    max_daily_loss = float(safety.get("max_daily_loss_r", 2.0))

    def guarded_signal():
        signal = original_signal()
        side = signal.get("action")
        if side not in {"BUY", "SELL"}:
            return signal
        now_ist = pd.Timestamp.now(tz="Asia/Kolkata")
        journal = getattr(v61, "journal", pd.DataFrame())
        if not journal.empty and "entry_time" in journal.columns:
            entries = pd.to_datetime(journal["entry_time"], utc=True, errors="coerce")
            today_mask = entries.dt.tz_convert("Asia/Kolkata").dt.date == now_ist.date()
            today = journal.loc[today_mask].copy()
            closed = today[today["status"].astype(str).str.upper().eq("CLOSED")]
            realized_r = pd.to_numeric(closed.get("R", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()
            if max_trades > 0 and len(today) >= max_trades:
                signal.update(action="HOLD", stop_loss=0.0, take_profit=0.0,
                              reason=f"Safety guard: {len(today)} trades already opened today (limit {max_trades}).")
                return signal
            if realized_r <= -max_daily_loss:
                signal.update(action="HOLD", stop_loss=0.0, take_profit=0.0,
                              reason=f"Safety guard: daily realized loss {realized_r:.2f}R reached -{max_daily_loss:.2f}R limit.")
                return signal
        if side not in allowed:
            signal.update(action="HOLD", stop_loss=0.0, take_profit=0.0,
                          reason=f"Adaptive filter: {side} side disabled by validated paper config.")
            return signal
        match = re.search(r"zone age ([0-9.]+)h", str(signal.get("reason", "")))
        if match and float(match.group(1)) > max_age:
            signal.update(action="HOLD", stop_loss=0.0, take_profit=0.0,
                          reason=f"Adaptive filter: zone age {match.group(1)}h exceeds {max_age}h.")
        return signal

    v61.get_v61_live_signal = guarded_signal
    before = set(pd.to_numeric(v61.journal.get("trade_id", pd.Series(dtype=float)), errors="coerce").dropna().astype(int))
    print(f"ADAPTIVE V62 | mode={cfg['mode']} | active={cfg['active_strategy']} "
          f"| max_zone_age={max_age}h | sides={sorted(allowed)} | daily_limit={max_trades if max_trades > 0 else "UNLIMITED"} "
          f"| daily_loss_limit=-{max_daily_loss}R | live=OFF")
    v61.process_paper_cycle()

    after = v61.journal.copy()
    if not after.empty:
        after["trade_id_num"] = pd.to_numeric(after["trade_id"], errors="coerce")
        new_open = after[
            after["trade_id_num"].notna()
            & ~after["trade_id_num"].astype(int).isin(before)
            & after["status"].astype(str).str.upper().eq("OPEN")
        ]
        for _, row in new_open.iterrows():
            trade = row.to_dict()
            trade["trade_id"] = int(trade["trade_id_num"])
            try:
                candles = v61.prepare_indicators(v61.get_live_candles())
                cutoff = pd.Timestamp.now(tz="UTC").floor("15min")
                candle_cutoff = pd.Timestamp(trade["signal_time"])
                candles = candles[candles["time"] <= candle_cutoff].sort_values("time").tail(80)
                notify_trade(trade, candles)
            except Exception as exc:
                print(f"Trade notification warning for #{trade['trade_id']}: {exc}")


if __name__ == "__main__":
    main()
