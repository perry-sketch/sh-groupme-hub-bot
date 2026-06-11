"""
app.py — Main Flask application.

Endpoints:
  POST /webhook  — GroupMe delivers every message here
  GET  /health   — uptime ping for Render / UptimeRobot
  GET  /         — basic status page
"""

import logging
import os
import sys
from datetime import datetime

import requests
from flask import Flask, request, jsonify

# ──────────────────────────────────────────────
# Logging — write to stdout + bot.log
# ──────────────────────────────────────────────
from config import LOG_FILE, BOT_ID, GROUPME_POST_URL, PORT, ADMIN_NAME

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# Late imports (after logging is configured)
# ──────────────────────────────────────────────
import data_manager as dm
import commands
from scheduler import build_scheduler

# ──────────────────────────────────────────────
# Flask app
# ──────────────────────────────────────────────
app = Flask(__name__)

# ──────────────────────────────────────────────
# GroupMe send helper
# ──────────────────────────────────────────────

def send_message(text: str):
    """Post a message to the GroupMe group as the bot."""
    if not text or not text.strip():
        return
    # GroupMe has a 1000-char limit — split if needed
    chunks = _split_message(text.strip(), limit=980)
    for chunk in chunks:
        try:
            resp = requests.post(
                GROUPME_POST_URL,
                json={"bot_id": BOT_ID, "text": chunk},
                timeout=10,
            )
            if resp.status_code != 202:
                logger.warning(f"GroupMe API returned {resp.status_code}: {resp.text[:200]}")
        except Exception as e:
            logger.error(f"send_message failed: {e}")


def _split_message(text: str, limit: int = 980) -> list[str]:
    """Split long messages at newlines to stay under GroupMe's char limit."""
    if len(text) <= limit:
        return [text]
    chunks = []
    current = ""
    for line in text.split("\n"):
        candidate = (current + "\n" + line).lstrip("\n")
        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = line
    if current:
        chunks.append(current)
    return chunks or [text[:limit]]


# ──────────────────────────────────────────────
# Webhook handler
# ──────────────────────────────────────────────

@app.route("/webhook", methods=["POST"])
def webhook():
    """
    GroupMe POSTs every group message here as JSON:
    {
      "id": "...",
      "sender_id": "1234567",
      "name": "Marcus",
      "text": "!help",
      "sender_type": "user" | "bot",
      ...
    }
    """
    payload = request.get_json(silent=True)
    if not payload:
        logger.warning("Webhook received empty or invalid JSON")
        return jsonify({"status": "ignored", "reason": "empty payload"}), 200

    sender_type = payload.get("sender_type", "")
    sender_id   = str(payload.get("sender_id", ""))
    sender_name = payload.get("name", "Unknown")
    text        = payload.get("text", "") or ""

    # ── Ignore bot messages (prevents infinite loops)
    if sender_type == "bot":
        return jsonify({"status": "ignored", "reason": "bot message"}), 200

    # ── Ignore empty messages
    if not text.strip():
        return jsonify({"status": "ignored", "reason": "empty text"}), 200

    logger.info(f"MSG from {sender_name} ({sender_id}): {text[:100]}")

    # ── Auto-register new members
    dm.upsert_member(sender_id, sender_name)

    # ── Dispatch to command/auto-response handler
    try:
        reply = commands.dispatch(sender_id, sender_name, text)
        if reply:
            send_message(reply)
    except Exception as e:
        logger.exception(f"Error handling message from {sender_name}: {e}")
        send_message("⚠️ Something went wrong processing that command. Please try again.")

    return jsonify({"status": "ok"}), 200


# ──────────────────────────────────────────────
# Health check
# ──────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health():
    """Used by Render and UptimeRobot to keep the service alive."""
    member_count = len(dm.get_all_members())
    open_tasks   = len(dm.get_all_open_tasks())
    next_events  = dm.get_upcoming_events(count=1)
    return jsonify({
        "status":        "ok",
        "timestamp":     datetime.utcnow().isoformat() + "Z",
        "members":       member_count,
        "open_tasks":    open_tasks,
        "next_event":    next_events[0]["title"] if next_events else None,
        "bot":           f"{ADMIN_NAME}'s GroupMe Bot",
    }), 200


# ──────────────────────────────────────────────
# Root
# ──────────────────────────────────────────────

@app.route("/", methods=["GET"])
def index():
    return (
        "<h2>GroupMe Bot — Online ✅</h2>"
        f"<p>Managed by <strong>{ADMIN_NAME}</strong></p>"
        "<p>POST messages to <code>/webhook</code></p>"
        "<p>Check status at <code>/health</code></p>"
    ), 200


# ──────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────

def _post_startup_message():
    """
    Posts the bot's welcome/intro message to the group when it comes online.
    Includes next upcoming event and open volunteer needs so the message is
    immediately useful, not just filler.
    """
    from datetime import datetime as _dt
    import data_manager as _dm

    events = _dm.get_upcoming_events(count=2)
    needs  = _dm.get_open_volunteer_needs()

    lines = [
        "👋 Hey everyone! The Steadfast Haven Hub Bot is online.",
        "",
        "I'm your assistant for Steadfast Haven, Byrd9 Studio & SEY Media. "
        "I'll keep you updated on events, tasks, and opportunities to plug in.",
        "",
    ]

    if events:
        lines.append("📅 Coming up:")
        for e in events:
            lines.append(f"   • {e['date']} — {e['title']}")
        lines.append("")

    if needs:
        lines.append("🙌 We need volunteers for:")
        for n in needs[:2]:
            lines.append(f"   • {n['title']} — reply !signup {n['id']} to help out")
        lines.append("")

    lines += [
        "Type !help to see everything I can do.",
        "Let's get to work. 💪 — Angelo Perry",
    ]

    send_message("\n".join(lines))
    logger.info("Startup message posted to group.")


if __name__ == "__main__":
    # Start the background scheduler
    scheduler = build_scheduler(send_fn=send_message)
    scheduler.start()
    logger.info(f"GroupMe bot starting on port {PORT}")
    # Post welcome message on boot (small delay so Flask is ready)
    import threading
    threading.Timer(3.0, _post_startup_message).start()
    app.run(host="0.0.0.0", port=PORT, debug=False)
