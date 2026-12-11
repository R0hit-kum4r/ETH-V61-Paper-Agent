"""Daily journal learner. Promotion is limited to simple trade filters and chronological OOS checks."""
from __future__ import annotations
import json
import re
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
JOURNAL = ROOT / "v61_paper_journal.csv"
CONFIG = ROOT / "adaptive_v62" / "config.json"
STATE = ROOT / "adaptive_v62" / "state.json"
REPORT_DIR = ROOT / "adaptive_v62" / "reports"
AGE_RE = re.compile(r"zone age ([0-9.]+)h", re.I)


def read_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def metrics(frame: pd.DataFrame) -> dict:
    if frame.empty:
        return {"trades": 0, "wins": 0, "losses": 0, "win_rate": 0.0,
                "net_r": 0.0, "expectancy_r": 0.0, "profit_factor": 0.0, "max_drawdown_r": 0.0}
    r = pd.to_numeric(frame["R"], errors="coerce").dropna().astype(float)
    if r.empty:
        return {"trades": 0, "wins": 0, "losses": 0, "win_rate": 0.0,
                "net_r": 0.0, "expectancy_r": 0.0, "profit_factor": 0.0, "max_drawdown_r": 0.0}
    gains = float(r[r > 0].sum())
    losses_abs = float(abs(r[r < 0].sum()))
    equity = r.cumsum()
    dd = equity.cummax().clip(lower=0) - equity
    return {"trades": int(len(r)), "wins": int((r > 0).sum()), "losses": int((r < 0).sum()),
            "win_rate": round(float((r > 0).mean() * 100), 2), "net_r": round(float(r.sum()), 3),
            "expectancy_r": round(float(r.mean()), 4),
            "profit_factor": round(gains / losses_abs, 4) if losses_abs else (999.0 if gains > 0 else 0.0),
            "max_drawdown_r": round(float(dd.max()), 3)}


def apply_filter(frame: pd.DataFrame, max_age: float, sides: list[str]) -> pd.DataFrame:
    mask = frame["side"].isin(sides)
    mask &= frame["zone_age_hours"].notna() & (frame["zone_age_hours"] <= max_age)
    return frame.loc[mask].copy()


def main() -> None:
    cfg = read_json(CONFIG, {})
    if not cfg or cfg.get("live_execution") is not False:
        raise RuntimeError("Missing/unsafe config: learning requires live_execution=false.")
    if not JOURNAL.exists():
        raise FileNotFoundError(f"Journal not found: {JOURNAL}")
    df = pd.read_csv(JOURNAL)
    required = {"trade_id", "signal_time", "side", "reason", "status", "R"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Journal missing required columns: {sorted(missing)}")
    df = df[df["status"].astype(str).str.upper().eq("CLOSED")].copy()
    df["R"] = pd.to_numeric(df["R"], errors="coerce")
    df = df.dropna(subset=["R"])
    df["signal_time"] = pd.to_datetime(df["signal_time"], utc=True, errors="coerce")
    df["trade_id_num"] = pd.to_numeric(df["trade_id"], errors="coerce")
    df["zone_age_hours"] = df["reason"].astype(str).str.extract(AGE_RE, expand=False).astype(float)
    df = df.sort_values(["signal_time", "trade_id_num"]).reset_index(drop=True)
    if df.empty:
        raise ValueError("No closed trades available for learning.")

    current = cfg["parameters"].copy()
    baseline = metrics(df)
    gates = cfg["promotion_gates"]
    split = int(len(df) * 0.70)
    train, test = df.iloc[:split].copy(), df.iloc[split:].copy()
    candidates = []
    for age in [2.0, 4.0, 6.0, 8.0, 12.0, 24.0]:
        for sides in [["BUY", "SELL"], ["BUY"], ["SELL"]]:
            tr = apply_filter(train, age, sides)
            if len(tr) < int(gates["minimum_candidate_train_trades"]):
                continue
            candidates.append({"max_zone_age_hours": age, "allowed_sides": sides,
                               "train": metrics(tr), "test": metrics(apply_filter(test, age, sides))})
    candidates.sort(key=lambda x: (x["train"]["expectancy_r"], x["train"]["profit_factor"]), reverse=True)
    best = candidates[0] if candidates else None

    state = read_json(STATE, {"last_run": None, "last_decision": "INITIALIZED", "promotion_count": 0})
    decision = "NO_CHANGE"
    reason = "No candidate passed all validation gates."
    promoted = False

    # Roll back only a strategy previously promoted by this learner.
    if cfg.get("active_strategy") != "v61-baseline" and cfg.get("deployed_at"):
        after = df[df["signal_time"] > pd.Timestamp(cfg["deployed_at"])]
        rg = cfg["rollback_gates"]
        recent = after.tail(int(rg["minimum_new_closed_trades"]))
        rm = metrics(recent)
        if len(recent) >= int(rg["minimum_new_closed_trades"]) and rm["expectancy_r"] <= float(rg["maximum_expectancy_r"]) and rm["profit_factor"] <= float(rg["maximum_profit_factor"]):
            previous = cfg.get("previous_parameters") or {"rr": 3.0, "max_zone_age_hours": 24.0, "allowed_sides": ["BUY", "SELL"], "fvg_min_atr": 0.10, "displacement_atr": 1.20, "ob_lookback": 6, "sl_buffer_atr": 0.10}
            cfg["parameters"] = previous
            cfg["active_strategy"] = "v61-baseline-rollback"
            cfg["previous_strategy"] = None
            cfg["previous_parameters"] = None
            cfg["deployed_at"] = None
            cfg["promoted_after_trade_id"] = None
            decision, reason = "ROLLBACK", f"Last {len(recent)} post-deployment trades breached rollback expectancy/PF gates."

    # Promotion uses an ordered 70/30 split; the optimizer cannot change RR or risk controls.
    if decision != "ROLLBACK" and best and len(df) >= int(gates["minimum_total_closed_trades"]) and len(train) >= int(gates["minimum_train_trades"]) and len(test) >= int(gates["minimum_test_trades"]):
        candidate_test = best["test"]
        baseline_test = metrics(test)
        improvement = candidate_test["expectancy_r"] - baseline_test["expectancy_r"]
        dd_worsening = candidate_test["max_drawdown_r"] - baseline_test["max_drawdown_r"]
        different = (best["max_zone_age_hours"] != float(current["max_zone_age_hours"]) or best["allowed_sides"] != current["allowed_sides"])
        passed = (different and candidate_test["trades"] >= int(gates["minimum_test_trades"])
                  and candidate_test["net_r"] > 0
                  and candidate_test["profit_factor"] >= float(gates["minimum_test_profit_factor"])
                  and improvement >= float(gates["minimum_test_expectancy_improvement_r"])
                  and dd_worsening <= float(gates["maximum_drawdown_worsening_r"]))
        if passed:
            cfg["previous_parameters"] = current
            cfg["previous_strategy"] = cfg.get("active_strategy", "v61-baseline")
            cfg["parameters"]["max_zone_age_hours"] = best["max_zone_age_hours"]
            cfg["parameters"]["allowed_sides"] = best["allowed_sides"]
            cfg["active_strategy"] = f"adaptive-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
            cfg["deployed_at"] = datetime.now(timezone.utc).isoformat()
            cfg["promoted_after_trade_id"] = int(df["trade_id_num"].max()) if df["trade_id_num"].notna().any() else None
            decision, reason, promoted = "PROMOTED_TO_PAPER", "Candidate passed chronological trade-filter holdout gates.", True
        else:
            decision, reason = "REJECTED", "Candidate failed one or more out-of-sample promotion gates."
    elif decision != "ROLLBACK":
        decision = "COLLECTING_DATA"
        reason = (f"Need >= {gates['minimum_total_closed_trades']} closed trades, "
                  f">= {gates['minimum_train_trades']} train and >= {gates['minimum_test_trades']} holdout trades. "
                  "No automatic promotion on the current small sample.")

    now = datetime.now(timezone.utc).isoformat()
    state.update({"last_run": now, "last_decision": decision, "last_reason": reason,
                  "baseline_metrics": baseline, "train_trades": len(train), "test_trades": len(test),
                  "best_research_candidate": best, "candidate_count": len(candidates)})
    if promoted:
        state["promotion_count"] = int(state.get("promotion_count", 0)) + 1
    CONFIG.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    STATE.write_text(json.dumps(state, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report = [
        "# ETH Adaptive Agent - Daily Learning Report", "",
        f"- Run time (UTC): {now}", f"- Decision: **{decision}**", f"- Reason: {reason}",
        f"- Active strategy: {cfg.get('active_strategy')}", "- Execution mode: **PAPER ONLY**", "",
        "## Journal baseline", "",
        f"- Closed trades: {baseline['trades']}", f"- Win rate: {baseline['win_rate']}%",
        f"- Net R: {baseline['net_r']}", f"- Expectancy: {baseline['expectancy_r']}R/trade",
        f"- Profit factor: {baseline['profit_factor']}", f"- Max drawdown: {baseline['max_drawdown_r']}R", "",
        "## Learning limits", "",
        "- v61 signal-generation rules remain the baseline; optimizer may only change max zone age and allowed sides.",
        "- Candidate testing is a chronological trade-filter replay using features parsed from the journal, not a full candle-level strategy backtest.",
        "- The current journal does not contain candle-by-candle signal features, spread or slippage; these limitations must be addressed before live use.",
        "- The optimizer cannot change RR, sizing, daily loss limits, or enable live execution.", "",
        "## Best research candidate", ""
    ]
    if best:
        report += [f"- Max zone age: {best['max_zone_age_hours']}h", f"- Allowed sides: {', '.join(best['allowed_sides'])}",
                   f"- Train metrics: {json.dumps(best['train'])}", f"- Holdout metrics: {json.dumps(best['test'])}"]
    else:
        report.append("Not enough eligible training trades to rank candidates.")
    report += ["", "## Baseline by side", ""]
    for side in ["BUY", "SELL"]:
        report.append(f"- {side}: {json.dumps(metrics(df[df['side'].eq(side)]))}")
    (REPORT_DIR / "latest.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
