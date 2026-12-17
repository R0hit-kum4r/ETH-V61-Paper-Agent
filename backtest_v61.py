"""Historical, paper-only candle replay for the frozen V61 ETH-USD strategy.

No exchange authentication or order placement. Signals are evaluated only after
each completed 15m candle. Entries are modeled at that signal candle's close;
SL/TP checks start on the following candle. If SL and TP both trade in one
candle, SL is assumed first (conservative). Fees/slippage are not modeled.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import v61_cloud_agent as v61

PRODUCT = "ETH-USD"
GRANULARITY = 900
URL = f"https://api.exchange.coinbase.com/products/{PRODUCT}/candles"
OUT = Path("backtest_results")


def iso(ts: pd.Timestamp) -> str:
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def download_candles(start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Download [start, end) in Coinbase-safe chunks of at most 300 bars."""
    warmup_start = start - pd.Timedelta(minutes=350 * 15)
    cursor = warmup_start
    rows: list[list[float]] = []
    session = requests.Session()
    session.headers.update({"User-Agent": "ETH-V61-paper-backtest/1.0"})

    while cursor < end:
        # A 299-interval span avoids Coinbase returning >300 inclusive bars.
        chunk_end = min(cursor + pd.Timedelta(seconds=GRANULARITY * 299), end)
        params = {
            "start": iso(cursor),
            "end": iso(chunk_end),
            "granularity": GRANULARITY,
        }
        response = None
        for attempt in range(6):
            response = session.get(URL, params=params, timeout=45)
            if response.status_code == 429 or response.status_code >= 500:
                time.sleep(min(2 ** attempt, 20))
                continue
            response.raise_for_status()
            break
        else:
            raise RuntimeError(f"Coinbase request failed after retries: {response.status_code}")
        payload = response.json()
        if not isinstance(payload, list):
            raise RuntimeError(f"Unexpected Coinbase response: {payload!r}")
        rows.extend(payload)
        cursor = chunk_end
        time.sleep(0.15)

    if not rows:
        raise RuntimeError("Coinbase returned no historical candles.")

    df = pd.DataFrame(rows, columns=["time", "low", "high", "open", "close", "volume"])
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    for col in ["low", "high", "open", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = (df.dropna().drop_duplicates("time").sort_values("time").reset_index(drop=True))
    return df


def make_zone(data: pd.DataFrame, i: int) -> dict | None:
    """Create the V61 zone at exactly candle i, without reading later candles."""
    current = data.iloc[i]
    if current["time"].weekday() >= 5 or v61.is_sideways(data, i):
        return None
    if current["EMA20"] > current["EMA50"]:
        side, trend = "BUY", "BULLISH"
    elif current["EMA20"] < current["EMA50"]:
        side, trend = "SELL", "BEARISH"
    else:
        return None

    fvg = v61.get_fvg(data, i, side)
    if fvg is None:
        return None
    ob = v61.find_order_block(data, i, side)
    if ob is None:
        return None
    overlap_low = max(ob["zone_low"], fvg["fvg_low"])
    overlap_high = min(ob["zone_high"], fvg["fvg_high"])
    if overlap_high < overlap_low:
        return None
    return {
        "side": side,
        "trend": trend,
        "zone_low": float(ob["zone_low"]),
        "zone_high": float(ob["zone_high"]),
        "fvg_time": fvg["fvg_time"],
        "ob_index": int(ob["ob_index"]),
    }


def signal_at(data: pd.DataFrame, i: int, zones: list[dict], params: dict) -> dict | None:
    current = data.iloc[i]
    now = current["time"]
    if now.weekday() >= 5 or v61.is_sideways(data, i):
        return None
    if current["EMA20"] > current["EMA50"]:
        trend = "BULLISH"
    elif current["EMA20"] < current["EMA50"]:
        trend = "BEARISH"
    else:
        return None

    bullish_close = current["close"] > current["open"]
    bearish_close = current["close"] < current["open"]
    max_age = float(params.get("max_zone_age_hours", 24))
    allowed = set(params.get("allowed_sides", ["BUY", "SELL"]))
    rr = float(params.get("rr", 3.0))
    sl_buffer = float(params.get("sl_buffer_atr", v61.SL_BUFFER_ATR))

    for zone in reversed(zones):
        age = (now - zone["fvg_time"]).total_seconds() / 3600
        if age <= 0 or age > max_age or i <= zone["ob_index"]:
            continue
        if zone["side"] not in allowed or zone["side"] == "BUY" and trend != "BULLISH":
            continue
        if zone["side"] == "SELL" and trend != "BEARISH":
            continue

        low, high = zone["zone_low"], zone["zone_high"]
        if zone["side"] == "BUY":
            touched = current["low"] <= high and current["high"] >= low
            if not (touched and bullish_close):
                continue
            entry = float(current["close"])
            sl = low - float(current["ATR14"]) * sl_buffer
            risk = entry - sl
            if risk <= 0:
                continue
            return {"side": "BUY", "entry": entry, "sl": sl, "tp": entry + risk * rr,
                    "signal_time": now, "zone_age_hours": age}
        else:
            touched = current["high"] >= low and current["low"] <= high
            if not (touched and bearish_close):
                continue
            entry = float(current["close"])
            sl = high + float(current["ATR14"]) * sl_buffer
            risk = sl - entry
            if risk <= 0:
                continue
            return {"side": "SELL", "entry": entry, "sl": sl, "tp": entry - risk * rr,
                    "signal_time": now, "zone_age_hours": age}
    return None


def run_backtest(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, params: dict) -> pd.DataFrame:
    data = v61.prepare_indicators(df[df["time"] < end].sort_values("time").drop_duplicates("time").reset_index(drop=True))
    zones: list[dict] = []
    trades: list[dict] = []
    active: dict | None = None

    for i in range(51, len(data)):
        candle = data.iloc[i]
        candle_time = candle["time"]

        # Zones created at i-1 are known before the current candle closes,
        # matching V61's build_zones(data, i-1) behavior.
        zone_idx = i - 1
        if zone_idx >= 50:
            z = make_zone(data, zone_idx)
            if z is not None:
                zones.append(z)

        zones = [z for z in zones if candle_time - z["fvg_time"] <= pd.Timedelta(hours=24)]

        # First manage any open position using this candle, after entry candle.
        if active is not None and candle_time > active["signal_time"]:
            if active["side"] == "BUY":
                sl_hit = float(candle["low"]) <= active["sl"]
                tp_hit = float(candle["high"]) >= active["tp"]
            else:
                sl_hit = float(candle["high"]) >= active["sl"]
                tp_hit = float(candle["low"]) <= active["tp"]

            if sl_hit or tp_hit:
                # Conservative tie-break: stop loss wins if both levels touched.
                won = bool(tp_hit and not sl_hit)
                active["exit_time"] = candle_time
                active["exit_price"] = active["tp"] if won else active["sl"]
                active["outcome"] = "WIN" if won else "LOSS"
                active["R"] = float(params.get("rr", 3.0)) if won else -1.0
                active["exit_reason"] = "TAKE_PROFIT" if won else "STOP_LOSS"
                trades.append(active)
                active = None
                # Live V61 may open a new trade after a completed exit.

        if active is not None:
            continue
        if candle_time < start or candle_time >= end:
            continue

        sig = signal_at(data, i, zones, params)
        if sig is not None:
            risk = abs(sig["entry"] - sig["sl"])
            active = {
                "trade_id": len(trades) + 1,
                **sig,
                "risk_price": risk,
                "exit_time": pd.NaT,
                "exit_price": np.nan,
                "outcome": "OPEN",
                "R": np.nan,
                "exit_reason": "OPEN_AT_END",
            }

    if active is not None:
        trades.append(active)
    return pd.DataFrame(trades)


def summarize(trades: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, candles: int) -> dict:
    closed = trades[trades["outcome"].isin(["WIN", "LOSS"])].copy() if not trades.empty else trades
    wins = int((closed["R"] > 0).sum()) if not closed.empty else 0
    losses = int((closed["R"] < 0).sum()) if not closed.empty else 0
    gross_win = float(closed.loc[closed["R"] > 0, "R"].sum()) if not closed.empty else 0.0
    gross_loss = abs(float(closed.loc[closed["R"] < 0, "R"].sum())) if not closed.empty else 0.0
    r_values = closed["R"].astype(float).tolist() if not closed.empty else []
    equity = np.cumsum(r_values)
    peaks = np.maximum.accumulate(np.r_[0.0, equity]) if len(equity) else np.array([0.0])
    dd = peaks[1:] - equity if len(equity) else np.array([0.0])
    total_r = float(sum(r_values))
    count = len(closed)
    monthly = []
    if count:
        closed["exit_month"] = pd.to_datetime(closed["exit_time"], utc=True).dt.strftime("%Y-%m")
        for month, group in closed.groupby("exit_month"):
            monthly.append({
                "month": month,
                "trades": int(len(group)),
                "wins": int((group["R"] > 0).sum()),
                "net_R": round(float(group["R"].sum()), 4),
            })
    return {
        "product": PRODUCT,
        "timeframe": "15m",
        "requested_start_utc": iso(start),
        "requested_end_utc_exclusive": iso(end),
        "candles_downloaded_including_warmup": int(candles),
        "closed_trades": int(count),
        "open_at_end": int((trades["outcome"] == "OPEN").sum()) if not trades.empty else 0,
        "wins": wins,
        "losses": losses,
        "win_rate_pct": round(wins / count * 100, 4) if count else 0.0,
        "profit_factor": round(gross_win / gross_loss, 4) if gross_loss else None,
        "net_R": round(total_r, 4),
        "expectancy_R_per_trade": round(total_r / count, 5) if count else 0.0,
        "max_drawdown_R": round(float(dd.max()), 4) if len(dd) else 0.0,
        "monthly": monthly,
        "execution_assumptions": {
            "entry": "signal candle close",
            "exit": "subsequent candle high/low",
            "same_candle_sl_tp": "SL first",
            "fees": "not included",
            "slippage": "not included",
            "weekend_filter": "preserved from V61",
            "max_one_open_trade": True,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2024-02-19")
    parser.add_argument("--end", default="2026-02-20", help="Exclusive UTC date; use 2026-02-20 to include Feb 19.")
    parser.add_argument("--compare-candidate", action="store_true", help="Replay the current frozen candidate for historical stress testing only.")
    args = parser.parse_args()
    start = pd.Timestamp(args.start, tz="UTC")
    end = pd.Timestamp(args.end, tz="UTC")
    if end <= start:
        raise ValueError("--end must be after --start")

    OUT.mkdir(exist_ok=True)
    print(f"Downloading {PRODUCT} 15m candles: {iso(start)} to {iso(end)} (end exclusive)")
    df = download_candles(start, end)
    target = df[(df["time"] >= start) & (df["time"] < end)]
    expected = int((end - start).total_seconds() // GRANULARITY)
    coverage = len(target) / expected * 100 if expected else 0
    print(f"Target candles: {len(target):,}/{expected:,} ({coverage:.2f}% coverage)")
    if coverage < 98:
        raise RuntimeError(f"Historical candle coverage is only {coverage:.2f}%; refusing to publish incomplete backtest.")

    with open("adaptive_v62/config.json", encoding="utf-8") as f:
        config = json.load(f)
    params = {**config.get("parameters", {})}
    # Always replay the original baseline (not the potentially promoted V62 configuration).
    params.update(rr=3.0, max_zone_age_hours=24.0, allowed_sides=["BUY", "SELL"])
    trades = run_backtest(df, start, end, params)
    metrics = summarize(trades, start, end, len(df))
    trades.to_csv(OUT / "trades.csv", index=False)
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    comparison = None
    validation_file = Path("adaptive_v62/validation.json")
    if args.compare_candidate and validation_file.exists():
        candidate = json.loads(validation_file.read_text())["candidate"]["params"]
        candidate_trades = run_backtest(df, start, end, candidate)
        candidate_trades.to_csv(OUT / "candidate_trades.csv", index=False)
        comparison = summarize(candidate_trades, start, end, len(df))
        comparison["parameters"] = candidate
        (OUT / "candidate_metrics.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")
    lines = [
        "# ETH-USD V61 Historical Paper Backtest",
        "",
        f"- Period (UTC): {iso(start)} to {iso(end)} (end exclusive)",
        "- Timeframe: 15 minutes",
        "- Strategy: existing V61 EMA20/EMA50 + FVG/OB retest + sideways/weekend filters",
        f"- RR: {params.get('rr', 3.0)}:1",
        f"- Candle coverage: {len(target):,}/{expected:,} ({coverage:.2f}%)",
        "",
        "## Results",
        "",
    ]
    for key in ["closed_trades", "open_at_end", "wins", "losses", "win_rate_pct", "profit_factor", "net_R", "expectancy_R_per_trade", "max_drawdown_R"]:
        lines.append(f"- {key}: {metrics[key]}")
    if comparison:
        lines += ["", "## Historical candidate stress test (research only)", "",
                  f"- Parameters: {comparison['parameters']}",
                  f"- Closed: {comparison['closed_trades']} | Gross net R: {comparison['net_R']} | PF: {comparison['profit_factor']}",
                  "- This test uses earlier market data, not forward evidence. It cannot promote a strategy."]
    lines += [
        "",
        "## Assumptions and limitations",
        "",
        "- Entry is modeled at the signal candle close; exits are checked from the next candle onward.",
        "- If SL and TP both fall inside one candle range, SL is counted first.",
        "- Fees and slippage are not included; results are gross and may be overstated.",
        "- V61 weekend filter is preserved even though ETH trades 24/7.",
        "- This is a historical paper simulation, not live-market testing or real order execution.",
        "",
        "## Monthly closed-trade results",
        "",
        "| Month | Trades | Wins | Net R |",
        "|---|---:|---:|---:|",
    ]
    for m in metrics["monthly"]:
        lines.append(f"| {m['month']} | {m['trades']} | {m['wins']} | {m['net_R']} |")
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print((OUT / "report.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
