import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
cfg = json.loads((ROOT / "adaptive_v62" / "config.json").read_text())
assert cfg["live_execution"] is False
safety = cfg["immutable_risk_controls"]
assert safety["paper_only"] is True
assert cfg["parameters"]["rr"] == 3.0
assert 0 < cfg["parameters"]["max_zone_age_hours"] <= 24.0
assert set(cfg["parameters"]["allowed_sides"]) in ({"BUY", "SELL"}, {"BUY"}, {"SELL"})
assert safety["max_trades_per_day"] == 0
assert safety["unlimited_paper_trade_collection"] is True
assert safety["max_daily_loss_r"] == 2
print("Safety/config smoke test passed.")
