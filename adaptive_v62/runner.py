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

    v61.RR = 3.0
    v61.MAX_ZONE_AGE_HOURS = float(params["max_zone_age_hours"])
    original_signal = v61.get_v61_live_signal
    allowed = set(params.get("allowed_sides", ["BUY", "SELL"]))
    max_age = float(params["max_zone_age_hours"])
    max_trades = int(safety.get("max_trades_per_day", 2))
    max_daily_loss = float(safety.get("max_daily_loss_r", 2.0))

    def guarded_signal():
        signal = original_signal()
        side = signal.get("action")
        if side not in {"BUY", "SELL"}:
            return signal
        # Daily guard uses India local calendar day, matching the user's trading journal.
        now_ist = pd.Timestamp.now(tz="Asia/Kolkata")
        journal = getattr(v61, "journal", pd.DataFrame())
        if not journal.empty and "entry_time" in journal.columns:
            entries = pd.to_datetime(journal["entry_time"], utc=True, errors="coerce")
            today_mask = entries.dt.tz_convert("Asia/Kolkata").dt.date == now_ist.date()
            today = journal.loc[today_mask].copy()
            closed = today[today["status"].astype(str).str.upper().eq("CLOSED")]
            realized_r = pd.to_numeric(closed.get("R", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()
            if len(today) >= max_trades:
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
    print(f"ADAPTIVE V62 | mode={cfg['mode']} | active={cfg['active_strategy']} "
          f"| max_zone_age={max_age}h | sides={sorted(allowed)} | daily_limit={max_trades} "
          f"| daily_loss_limit=-{max_daily_loss}R | live=OFF")
    v61.process_paper_cycle()


if __name__ == "__main__":
    main()
