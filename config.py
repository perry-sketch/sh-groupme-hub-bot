"""
config.py — GroupMe Bot Configuration
Replace the placeholder values with your real credentials.
See README.md for instructions on getting these values.
"""

import os

# ──────────────────────────────────────────────
# GroupMe Credentials
# ──────────────────────────────────────────────

# Your bot's ID from dev.groupme.com/bots
BOT_ID = os.environ.get("BOT_ID", "YOUR_BOT_ID_HERE")

# The GroupMe group ID your bot lives in
GROUP_ID = os.environ.get("GROUP_ID", "YOUR_GROUP_ID_HERE")

# GroupMe Access Token (from dev.groupme.com — top-right "Access Token")
ACCESS_TOKEN = os.environ.get("ACCESS_TOKEN", "YOUR_ACCESS_TOKEN_HERE")

# ──────────────────────────────────────────────
# Admin Settings
# ──────────────────────────────────────────────

# Angelo's GroupMe user_id — admin commands are locked to this ID.
# Find it by sending a message to the group and checking the webhook payload.
ADMIN_USER_ID = os.environ.get("ADMIN_USER_ID", "YOUR_GROUPME_USER_ID_HERE")

# Human-readable admin name shown in bot replies
# Set ADMIN_NAME env var on Render — leave blank to hide from public replies
ADMIN_NAME = os.environ.get("ADMIN_NAME", "Admin")

# Admin contact info for "who's in charge" auto-response
ADMIN_CONTACT = os.environ.get("ADMIN_CONTACT", "")

# ──────────────────────────────────────────────
# Organization Info
# ──────────────────────────────────────────────

ORG_NAME = "Steadfast Haven / Byrd9 Studio / SEY Media"

# Roles recognized by the bot
VALID_ROLES = [
    "volunteer",
    "staff",
    "crew",
    "admin",
    "board",
    "intern",
    "contractor",
    "partner",
    "member",
]

# ──────────────────────────────────────────────
# GroupMe API
# ──────────────────────────────────────────────

GROUPME_API_URL = "https://api.groupme.com/v3"
GROUPME_POST_URL = "https://api.groupme.com/v3/bots/post"

# ──────────────────────────────────────────────
# App Settings
# ──────────────────────────────────────────────

# Port Flask listens on (Render sets this automatically)
PORT = int(os.environ.get("PORT", 5000))

# How many upcoming events to show in auto-responses
AUTO_RESPONSE_EVENT_COUNT = 3

# Max poll options allowed
MAX_POLL_OPTIONS = 5

# ──────────────────────────────────────────────
# Weekly Meeting Defaults
# (Override via env vars or !setmeeting command)
# ──────────────────────────────────────────────

# Day of week: monday, tuesday, wednesday, thursday, friday, saturday, sunday
MEETING_DAY     = os.environ.get("MEETING_DAY", "thursday")
MEETING_TIME    = os.environ.get("MEETING_TIME", "7:00 PM")
MEETING_LOCATION = os.environ.get("MEETING_LOCATION", "TBD")

# Cron day abbreviation map
DAY_CRON = {
    "monday": "mon", "tuesday": "tue", "wednesday": "wed",
    "thursday": "thu", "friday": "fri", "saturday": "sat", "sunday": "sun",
}

# ──────────────────────────────────────────────
# Data File Paths
# ──────────────────────────────────────────────

import os as _os

_BASE = _os.path.dirname(_os.path.abspath(__file__))
DATA_DIR = _os.path.join(_BASE, "data")

MEMBERS_FILE    = _os.path.join(DATA_DIR, "members.json")
TASKS_FILE      = _os.path.join(DATA_DIR, "tasks.json")
EVENTS_FILE     = _os.path.join(DATA_DIR, "events.json")
POLLS_FILE      = _os.path.join(DATA_DIR, "polls.json")
VOLUNTEERS_FILE = _os.path.join(DATA_DIR, "volunteers.json")
TEAMS_FILE      = _os.path.join(DATA_DIR, "teams.json")
MEETING_FILE    = _os.path.join(DATA_DIR, "meeting.json")
LOG_FILE        = _os.path.join(_BASE, "bot.log")
