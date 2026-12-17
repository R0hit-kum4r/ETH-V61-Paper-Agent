"""Once per India-local day: summary of yesterday, overall results and feedback."""
import json
import os
from pathlib import Path
import pandas as pd

from adaptive_v62.feedback import summarize_feedback
from adaptive_v62.learning import metrics
from adaptive_v62.notifications import _telegram

HERE = Path(__file__).parent
MARKER = HERE / "daily_report_sent.json"


def maybe_send_report(journal, now=None):
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    now = pd.Timestamp.now(tz="Asia/Kolkata") if now is None else pd.Timestamp(now).tz_convert("Asia/Kolkata")
    day = str(now.date())
    if now.hour < 6 or (MARKER.exists() and json.loads(MARKER.read_text()).get("date") == day):
        return False
    previous = (now - pd.Timedelta(days=1)).date()
    entries = pd.to_datetime(journal["entry_time"], utc=True, errors="coerce").dt.tz_convert("Asia/Kolkata").dt.date
    exits = pd.to_datetime(journal["exit_time"], utc=True, errors="coerce").dt.tz_convert("Asia/Kolkata").dt.date
    closed = journal[journal["status"].eq("CLOSED")]
    daily = metrics(journal[journal["status"].eq("CLOSED") & exits.eq(previous)])
    overall = metrics(closed)
    state = json.loads((HERE / "state.json").read_text())
    cfg = json.loads((HERE / "config.json").read_text())
    try:
        feedback = summarize_feedback(journal)
        feedback_text = "\n".join(f"{k}: {v['count']} reactions | {v['wins']}W/{v['losses']}L closed" for k,v in feedback.items())
    except Exception:
        feedback_text = "Feedback unavailable: check encryption credential."
    msg = (
        f"🤖 ETH V62 DAILY PAPER REPORT\n{previous} (IST)\n\n"
        f"New entries: {int(entries.eq(previous).sum())}\n"
        f"Closed: {daily['trades']} | {daily['wins']}W / {daily['losses']}L\n"
        f"Gross return: {daily['net_r']:+.2f}R | Win rate: {daily['win_rate']:.2f}%\n"
        f"Overall: {overall['trades']} closed | {overall['win_rate']:.2f}% | {overall['net_r']:+.2f}R\n"
        f"Open now: {int(journal['status'].eq('OPEN').sum())}\n\n"
        f"Strategy: {cfg['active_strategy']}\nLearning: {state.get('last_decision')}\n"
        f"{state.get('last_reason', '')}\n\n"
        f"Private feedback (all time):\n{feedback_text}\n\n"
        "PAPER ONLY • Gross journal R excludes execution costs. No real orders."
    )
    _telegram("sendMessage", token, {"chat_id": chat, "text": msg})
    MARKER.write_text(json.dumps({"date": day}) + "\n")
    return True
