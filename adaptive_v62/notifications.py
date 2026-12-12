"""Telegram/email notifications and trader reaction capture for V62 paper trades."""
from __future__ import annotations
import json, os, smtplib
from email.message import EmailMessage
from pathlib import Path
from datetime import datetime, timezone
import requests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = ROOT / "adaptive_v62"
OFFSET_FILE = STATE_DIR / "telegram_feedback_offset.json"
REACTIONS = [
    [{"text": "👍 Agree", "callback_data": "AGREE"},
     {"text": "👎 Disagree", "callback_data": "DISAGREE"}],
    [{"text": "🤔 Hesitated", "callback_data": "HESITATED"},
     {"text": "⏭ Missed", "callback_data": "MISSED"}],
]

def _json(path, default):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError): return default

def _telegram(method, token, payload=None, files=None):
    response = requests.post(
        f"https://api.telegram.org/bot{token}/{method}",
        data=payload or {}, files=files, timeout=35
    )
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"): raise RuntimeError(f"Telegram API error: {result}")
    return result["result"]

def poll_feedback():
    """Read button taps and replies; acknowledge them in Telegram without publishing notes to GitHub."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id: return
    offset_state = _json(OFFSET_FILE, {"offset": 0})
    updates = _telegram("getUpdates", token, {
        "offset": int(offset_state.get("offset", 0)),
        "timeout": 0, "allowed_updates": json.dumps(["message", "callback_query"])
    })
    new_offset = int(offset_state.get("offset", 0))
    for update in updates:
        new_offset = max(new_offset, int(update["update_id"]) + 1)
        if "callback_query" in update:
            cq = update["callback_query"]
            msg = cq.get("message", {})
            caption = str(msg.get("caption", ""))
            match = __import__("re").search(r"TRADE #([0-9]+)", caption)
            reaction = str(cq.get("data", "")).upper()
            if match and msg.get("chat", {}).get("id") == int(chat_id):
                trade_id = match.group(1)
                _telegram("answerCallbackQuery", token, {
                    "callback_query_id": cq["id"], "text": f"{reaction} noted for trade #{trade_id}"
                })
                _telegram("sendMessage", token, {
                    "chat_id": chat_id,
                    "text": f"📝 Your reaction for ETH paper trade #{trade_id}: {reaction}. It remains in this Telegram chat."
                })
        elif "message" in update:
            msg = update["message"]
            reply = msg.get("reply_to_message", {})
            caption = str(reply.get("caption", ""))
            match = __import__("re").search(r"TRADE #([0-9]+)", caption)
            if match and msg.get("chat", {}).get("id") == int(chat_id):
                trade_id = match.group(1)
                _telegram("sendMessage", token, {
                    "chat_id": chat_id,
                    "text": f"📝 Note received for ETH paper trade #{trade_id}. Your original reply is kept in this Telegram chat."
                })
    OFFSET_FILE.write_text(json.dumps({"offset": new_offset}, indent=2) + "\n", encoding="utf-8")

def send_test_message():
    """Send a clearly labelled Telegram connectivity test; does not create a trade."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID repository secret.")
    result = _telegram("sendMessage", token, {
        "chat_id": chat_id,
        "text": (
            "✅ ETH V62 TELEGRAM TEST SUCCESSFUL\\n\\n"
            "Your bot token and chat ID are working.\\n"
            "This is a connectivity test only — no paper trade was opened and no real order was placed.\\n"
            "Weekend pause remains in effect."
        )
    })
    print(f"Telegram test message delivered. message_id={result.get('message_id')}")
def make_chart(candles, trade, path):
    frame = candles.tail(80).copy()
    fig, ax = plt.subplots(figsize=(12, 6))
    x = mdates.date2num(frame["time"].dt.to_pydatetime())
    for xi, (_, c) in zip(x, frame.iterrows()):
        up = float(c["close"]) >= float(c["open"])
        ax.vlines(xi, c["low"], c["high"], linewidth=1)
        bottom = min(c["open"], c["close"])
        height = max(abs(c["close"] - c["open"]), 0.15)
        ax.bar(xi, height, bottom=bottom, width=0.008, align="center", color=("#26a69a" if up else "#ef5350"))
    if "EMA20" in frame: ax.plot(x, frame["EMA20"], label="EMA20", linewidth=1)
    if "EMA50" in frame: ax.plot(x, frame["EMA50"], label="EMA50", linewidth=1)
    for val, label in [(trade["entry"], "PAPER ENTRY"), (trade["stop_loss"], "STOP LOSS"), (trade["take_profit"], "TAKE PROFIT")]:
        ax.axhline(float(val), linestyle="--", linewidth=1, label=f"{label}: {float(val):.2f}")
    ax.set_title(f"ETH-USD 15m | Paper trade #{trade['trade_id']} | {trade['side']}")
    ax.set_ylabel("Price (USD)")
    ax.xaxis_date(); ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b %H:%M"))
    ax.grid(True, alpha=.2); ax.legend(loc="best", fontsize=8)
    fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(path, dpi=140); plt.close(fig)

def _message(trade):
    return (
        f"🧪 ETH V62 PAPER TRADE #{trade['trade_id']}\n"
        f"Side: {trade['side']} | Timeframe: 15m\n"
        f"Entry: {float(trade['entry']):.2f}\n"
        f"SL: {float(trade['stop_loss']):.2f}\n"
        f"TP: {float(trade['take_profit']):.2f} | RR: 1:3\n"
        f"Reason: {trade['reason']}\n"
        f"Mode: PAPER ONLY — no real order placed.\n\n"
        "React to this exact setup using a button below. You can also reply to this message with your own note. Your reaction will be acknowledged in this Telegram chat with this trade ID."
    )

def notify_trade(trade, candles):
    image_path = ROOT / "adaptive_v62" / f"trade_{trade['trade_id']}_chart.png"
    make_chart(candles, trade, image_path)
    caption = _message(trade)
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat_id:
        with image_path.open("rb") as photo:
            result = _telegram("sendPhoto", token, {
                "chat_id": chat_id, "caption": caption,
                "reply_markup": json.dumps({"inline_keyboard": REACTIONS})
            }, files={"photo": photo})
    smtp_host = os.getenv("SMTP_HOST")
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    email_to = os.getenv("EMAIL_TO")
    email_from = os.getenv("EMAIL_FROM") or smtp_user
    if smtp_host and smtp_user and smtp_password and email_to and email_from:
        msg = EmailMessage()
        msg["Subject"] = f"ETH V62 PAPER {trade['side']} | Trade #{trade['trade_id']}"
        msg["From"], msg["To"] = email_from, email_to
        msg.set_content(caption)
        msg.add_attachment(image_path.read_bytes(), maintype="image", subtype="png",
                           filename=f"ETH_trade_{trade['trade_id']}_chart.png")
        port = int(os.getenv("SMTP_PORT") or "587")
        with smtplib.SMTP(smtp_host, port, timeout=30) as server:
            server.starttls(); server.login(smtp_user, smtp_password); server.send_message(msg)
    image_path.unlink(missing_ok=True)
    print(f"Notification processed for paper trade #{trade['trade_id']}.")
