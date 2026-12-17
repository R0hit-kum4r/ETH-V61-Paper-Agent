"""Private, encrypted reaction storage. The repository is public.

Only trade IDs and enumerated reactions are retained; free text and Telegram
identifiers are never written. A dedicated secret is optional; otherwise the
existing high-entropy bot token derives the key. Keep the key when rotating.
"""
import base64
import hashlib
import json
import os
from pathlib import Path

from cryptography.fernet import Fernet

FILE = Path(__file__).with_name("feedback.enc")
REACTIONS = {"AGREE", "DISAGREE", "HESITATED", "MISSED"}


def _cipher():
    secret = os.getenv("FEEDBACK_ENCRYPTION_KEY") or os.getenv("TELEGRAM_BOT_TOKEN")
    if not secret:
        raise RuntimeError("Feedback encryption credential not configured")
    key = hashlib.sha256(b"ETH-V62-feedback-v1\0" + secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def load_feedback():
    if not FILE.exists():
        return {}
    return json.loads(_cipher().decrypt(FILE.read_bytes()))


def save_reaction(trade_id, reaction):
    if reaction not in REACTIONS:
        raise ValueError("Unknown reaction")
    data = load_feedback()
    key = str(int(trade_id))
    if data.get(key) == reaction:
        return False
    data[key] = reaction
    tmp = FILE.with_suffix(".tmp")
    tmp.write_bytes(_cipher().encrypt(json.dumps(data, sort_keys=True).encode()))
    tmp.replace(FILE)
    return True


def summarize_feedback(journal):
    data = load_feedback()
    result = {}
    for reaction in sorted(REACTIONS):
        ids = {int(k) for k, v in data.items() if v == reaction}
        rows = journal[journal["trade_id"].isin(ids)]
        closed = rows[rows["status"].eq("CLOSED")]
        r = closed["R"].dropna().astype(float)
        result[reaction] = {
            "count": len(ids), "closed": len(r),
            "wins": int((r > 0).sum()), "losses": int((r < 0).sum()),
            "net_r": round(float(r.sum()), 2),
        }
    return result
