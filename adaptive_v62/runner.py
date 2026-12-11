"""Run the frozen v61 signal engine with validated paper-only filters."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CONFIG_PATH = Path(__file__).with_name("config.json")


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if cfg.get("live_execution") is not False or not cfg.get("immutable_risk_controls", {}).get("paper_only", False):
        raise RuntimeError("Safety stop: v62 runner is paper-only; live execution must remain disabled.")
    params = cfg["parameters"]
    import v61_cloud_agent as v61

    # Reuse the original v61 implementation; inject only validated config values.
    v61.RR = 3.0
    v61.MAX_ZONE_AGE_HOURS = float(params["max_zone_age_hours"])
    original_signal = v61.get_v61_live_signal
    allowed = set(params.get("allowed_sides", ["BUY", "SELL"]))
    max_age = float(params["max_zone_age_hours"])

    def guarded_signal():
        signal = original_signal()
        side = signal.get("action")
        if side in {"BUY", "SELL"}:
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
          f"| max_zone_age={max_age}h | sides={sorted(allowed)} | live=OFF")
    v61.process_paper_cycle()


if __name__ == "__main__":
    main()
