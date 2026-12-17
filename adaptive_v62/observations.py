"""Point-in-time, public-market-only features and decision records."""
import csv
from pathlib import Path
import re
import pandas as pd

FILE = Path(__file__).with_name("observations.csv")
FIELDS = ["signal_time", "strategy", "action", "reason", "trade_id", "price",
          "ema_gap_pct", "atr_pct", "zone_age_hours", "risk_pct", "session_utc"]


def record_observation(candles, signal, strategy, journal, before):
    import v61_cloud_agent as v61
    if not signal:
        return
    row = v61.prepare_indicators(candles).iloc[-1]
    timestamp = str(row["time"])
    if FILE.exists():
        with FILE.open(newline="") as src:
            if any(r["signal_time"] == timestamp for r in csv.DictReader(src)):
                return
    match = re.search(r"zone age ([0-9.]+)h", signal.get("reason", ""))
    price = float(row["close"])
    ids = pd.to_numeric(journal["trade_id"], errors="coerce")
    opened = journal[ids.notna() & ~ids.isin(before)]
    value = {
        "signal_time": timestamp, "strategy": strategy, "action": signal["action"],
        "reason": signal.get("reason", ""), "trade_id": int(opened.iloc[-1]["trade_id"]) if not opened.empty else "",
        "price": price, "ema_gap_pct": (float(row["EMA20"])-float(row["EMA50"]))/price*100,
        "atr_pct": float(row["ATR14"])/price*100, "zone_age_hours": match.group(1) if match else "",
        "risk_pct": abs(float(signal["entry"])-float(signal["stop_loss"]))/price*100 if signal["action"] in ("BUY","SELL") else "",
        "session_utc": ["00-06", "06-12", "12-18", "18-24"][row["time"].hour//6]
    }
    exists = FILE.exists()
    with FILE.open("a", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow(value)
