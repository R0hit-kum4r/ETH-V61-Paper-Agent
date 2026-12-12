import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
cfg = json.loads((ROOT / "adaptive_v62" / "config.json").read_text())
assert cfg["live_execution"] is False
assert cfg["immutable_risk_controls"]["paper_only"] is True
assert cfg["parameters"]["rr"] == 3.0
assert cfg["parameters"]["max_zone_age_hours"] == 24.0
assert cfg["parameters"]["allowed_sides"] == ["BUY", "SELL"]
assert cfg["immutable_risk_controls"]["max_trades_per_day"] == 0
assert cfg["immutable_risk_controls"]["unlimited_paper_trade_collection"] is True
print("Safety/config smoke test passed.")
