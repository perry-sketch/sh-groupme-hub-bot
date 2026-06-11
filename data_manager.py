"""
data_manager.py — JSON persistence layer
Handles all reads/writes for members, tasks, events, and polls.
Uses file locking to prevent corruption under concurrent requests.
"""

import json
import os
import uuid
from datetime import datetime
from threading import Lock
import logging

from config import (
    MEMBERS_FILE, TASKS_FILE, EVENTS_FILE, POLLS_FILE, VOLUNTEERS_FILE,
    TEAMS_FILE, MEETING_FILE, DATA_DIR,
    MEETING_DAY, MEETING_TIME, MEETING_LOCATION,
)

logger = logging.getLogger(__name__)

# Per-file locks so concurrent webhook hits don't corrupt JSON
_locks = {
    "members":    Lock(),
    "tasks":      Lock(),
    "events":     Lock(),
    "polls":      Lock(),
    "volunteers": Lock(),
    "teams":      Lock(),
    "meeting":    Lock(),
}

# ──────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────

def _default_teams() -> list:
    """Pre-built team structure for Steadfast Haven."""
    return [
        {
            "id": "events",
            "name": "Events Team",
            "description": "Coordinates all events, logistics, and day-of setup",
            "roles": ["volunteer", "staff"],
            "members": [],  # populated dynamically by role
        },
        {
            "id": "media",
            "name": "Media Team",
            "description": "Photography, video, social content for all orgs",
            "roles": ["crew", "contractor"],
            "members": [],
        },
        {
            "id": "outreach",
            "name": "Outreach Team",
            "description": "Community partnerships, donor relations, sponsor engagement",
            "roles": ["staff", "partner", "board"],
            "members": [],
        },
        {
            "id": "ops",
            "name": "Operations Team",
            "description": "Admin, logistics, day-to-day org support",
            "roles": ["staff", "intern", "admin"],
            "members": [],
        },
    ]


def _default_meeting() -> dict:
    return {
        "day":      MEETING_DAY,
        "time":     MEETING_TIME,
        "location": MEETING_LOCATION,
        "agenda":   [],          # list of agenda items (strings)
        "rsvps":    {},          # {user_id: "yes" | "no" | "maybe"}
        "attendance": [],        # list of {user_id, name, week} for history
        "notes":    "",
    }


def _ensure_data_dir():
    """Create the data/ directory and empty files if they don't exist."""
    os.makedirs(DATA_DIR, exist_ok=True)
    defaults = {
        MEMBERS_FILE:    [],
        TASKS_FILE:      [],
        EVENTS_FILE:     [],
        VOLUNTEERS_FILE: [],
        TEAMS_FILE:      _default_teams(),
        POLLS_FILE:      {"active": False, "question": "", "options": [], "votes": {}, "created_at": None},
        MEETING_FILE:    _default_meeting(),
    }
    for path, default in defaults.items():
        if not os.path.exists(path):
            _write_raw(path, default)

def _read_raw(path: str):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

def _write_raw(path: str, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

def _now() -> str:
    return datetime.utcnow().isoformat()

def _today() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d")

# ──────────────────────────────────────────────
# MEMBERS
# ──────────────────────────────────────────────

def get_all_members() -> list:
    with _locks["members"]:
        data = _read_raw(MEMBERS_FILE)
        return data if isinstance(data, list) else []

def get_member(user_id: str) -> dict | None:
    members = get_all_members()
    for m in members:
        if m.get("user_id") == str(user_id):
            return m
    return None

def upsert_member(user_id: str, name: str, role: str = "member") -> dict:
    """Add member if not exists; update name if they already exist."""
    with _locks["members"]:
        data = _read_raw(MEMBERS_FILE)
        if not isinstance(data, list):
            data = []
        existing = next((m for m in data if m["user_id"] == str(user_id)), None)
        if existing:
            existing["name"] = name  # keep name current
            _write_raw(MEMBERS_FILE, data)
            return existing
        new_member = {
            "user_id":     str(user_id),
            "name":        name,
            "role":        role,
            "joined_date": _today(),
        }
        data.append(new_member)
        _write_raw(MEMBERS_FILE, data)
        logger.info(f"New member registered: {name} ({user_id})")
        return new_member

def set_member_role(user_id: str, role: str) -> bool:
    """Update a member's role. Returns True if found and updated."""
    with _locks["members"]:
        data = _read_raw(MEMBERS_FILE)
        if not isinstance(data, list):
            return False
        for m in data:
            if m["user_id"] == str(user_id):
                m["role"] = role
                _write_raw(MEMBERS_FILE, data)
                return True
        return False

def find_member_by_name(name: str) -> dict | None:
    """Case-insensitive partial name search."""
    members = get_all_members()
    name_lower = name.lower().lstrip("@")
    for m in members:
        if name_lower in m["name"].lower():
            return m
    return None

def get_members_by_role(role: str) -> list:
    return [m for m in get_all_members() if m.get("role", "").lower() == role.lower()]

# ──────────────────────────────────────────────
# TASKS
# ──────────────────────────────────────────────

def get_all_tasks() -> list:
    with _locks["tasks"]:
        data = _read_raw(TASKS_FILE)
        return data if isinstance(data, list) else []

def get_tasks_for_user(user_id: str, status: str = "open") -> list:
    tasks = get_all_tasks()
    return [t for t in tasks if t.get("assigned_to") == str(user_id) and t.get("status") == status]

def add_task(assigned_to_id: str, assigned_to_name: str, description: str) -> dict:
    with _locks["tasks"]:
        data = _read_raw(TASKS_FILE)
        if not isinstance(data, list):
            data = []
        # Find next task number
        task_num = max((t.get("id", 0) for t in data), default=0) + 1
        task = {
            "id":               task_num,
            "assigned_to":      str(assigned_to_id),
            "assigned_to_name": assigned_to_name,
            "description":      description,
            "status":           "open",
            "created_at":       _now(),
            "completed_at":     None,
        }
        data.append(task)
        _write_raw(TASKS_FILE, data)
        return task

def complete_task(user_id: str, task_id: int) -> dict | None:
    """Mark a task complete. Returns the task if found and owned by user, else None."""
    with _locks["tasks"]:
        data = _read_raw(TASKS_FILE)
        if not isinstance(data, list):
            return None
        for t in data:
            if t.get("id") == task_id and t.get("assigned_to") == str(user_id) and t.get("status") == "open":
                t["status"] = "done"
                t["completed_at"] = _now()
                _write_raw(TASKS_FILE, data)
                return t
        return None

def clear_completed_tasks() -> int:
    """Remove all done tasks. Returns count removed."""
    with _locks["tasks"]:
        data = _read_raw(TASKS_FILE)
        if not isinstance(data, list):
            return 0
        before = len(data)
        data = [t for t in data if t.get("status") != "done"]
        _write_raw(TASKS_FILE, data)
        return before - len(data)

def get_all_open_tasks() -> list:
    return [t for t in get_all_tasks() if t.get("status") == "open"]

# ──────────────────────────────────────────────
# EVENTS / CALENDAR
# ──────────────────────────────────────────────

def get_all_events() -> list:
    with _locks["events"]:
        data = _read_raw(EVENTS_FILE)
        return data if isinstance(data, list) else []

def get_upcoming_events(count: int = 3) -> list:
    today = datetime.utcnow().date()
    events = get_all_events()
    upcoming = []
    for e in events:
        try:
            # Support MM/DD and YYYY-MM-DD
            raw = e.get("date", "")
            if "/" in raw:
                # MM/DD — assume current or next year
                month, day = map(int, raw.split("/")[:2])
                year = today.year
                ev_date = datetime(year, month, day).date()
                if ev_date < today:
                    ev_date = datetime(year + 1, month, day).date()
            else:
                ev_date = datetime.fromisoformat(raw).date()
            upcoming.append({**e, "_date_obj": ev_date})
        except Exception:
            pass
    upcoming.sort(key=lambda x: x["_date_obj"])
    future = [e for e in upcoming if e["_date_obj"] >= today]
    # Strip internal key
    for e in future:
        e.pop("_date_obj", None)
    return future[:count]

def add_event(date_str: str, title: str, description: str = "") -> dict:
    with _locks["events"]:
        data = _read_raw(EVENTS_FILE)
        if not isinstance(data, list):
            data = []
        event_id = str(uuid.uuid4())[:8]
        event = {
            "id":          event_id,
            "date":        date_str,
            "title":       title,
            "description": description,
            "created_at":  _now(),
        }
        data.append(event)
        _write_raw(EVENTS_FILE, data)
        return event

def remove_event(event_id: str) -> bool:
    with _locks["events"]:
        data = _read_raw(EVENTS_FILE)
        if not isinstance(data, list):
            return False
        before = len(data)
        data = [e for e in data if e.get("id") != event_id]
        _write_raw(EVENTS_FILE, data)
        return len(data) < before

# ──────────────────────────────────────────────
# POLLS
# ──────────────────────────────────────────────

def _default_poll() -> dict:
    return {
        "active":     False,
        "question":   "",
        "options":    [],
        "votes":      {},       # {user_id: option_index}
        "created_at": None,
    }

def get_poll() -> dict:
    with _locks["polls"]:
        data = _read_raw(POLLS_FILE)
        if not isinstance(data, dict):
            return _default_poll()
        return data

def create_poll(question: str, options: list) -> dict:
    with _locks["polls"]:
        poll = {
            "active":     True,
            "question":   question,
            "options":    options,
            "votes":      {},
            "created_at": _now(),
        }
        _write_raw(POLLS_FILE, poll)
        return poll

def cast_vote(user_id: str, option_index: int) -> bool:
    """Record a vote. Returns False if poll not active or option invalid."""
    with _locks["polls"]:
        poll = _read_raw(POLLS_FILE)
        if not isinstance(poll, dict) or not poll.get("active"):
            return False
        if option_index < 0 or option_index >= len(poll.get("options", [])):
            return False
        poll["votes"][str(user_id)] = option_index
        _write_raw(POLLS_FILE, poll)
        return True

def get_poll_results() -> dict:
    poll = get_poll()
    if not poll.get("options"):
        return {}
    tally = {i: 0 for i in range(len(poll["options"]))}
    for _, idx in poll.get("votes", {}).items():
        if idx in tally:
            tally[idx] += 1
    return {
        "question": poll["question"],
        "options":  poll["options"],
        "tally":    tally,
        "total":    sum(tally.values()),
        "active":   poll["active"],
    }

def close_poll() -> bool:
    with _locks["polls"]:
        poll = _read_raw(POLLS_FILE)
        if not isinstance(poll, dict):
            return False
        poll["active"] = False
        _write_raw(POLLS_FILE, poll)
        return True

# ──────────────────────────────────────────────
# VOLUNTEER NEEDS
# ──────────────────────────────────────────────

def get_all_volunteer_needs() -> list:
    with _locks["volunteers"]:
        data = _read_raw(VOLUNTEERS_FILE)
        return data if isinstance(data, list) else []

def get_open_volunteer_needs() -> list:
    return [n for n in get_all_volunteer_needs() if n.get("status") == "open"]

def add_volunteer_need(title: str, description: str = "", date_str: str = "", slots: int = 1) -> dict:
    """Admin creates a volunteer opportunity."""
    with _locks["volunteers"]:
        data = _read_raw(VOLUNTEERS_FILE)
        if not isinstance(data, list):
            data = []
        need_id = str(uuid.uuid4())[:6].upper()
        need = {
            "id":          need_id,
            "title":       title,
            "description": description,
            "date":        date_str,
            "slots":       slots,
            "signups":     [],   # list of {user_id, name, signed_up_at}
            "status":      "open",
            "created_at":  _now(),
        }
        data.append(need)
        _write_raw(VOLUNTEERS_FILE, data)
        return need

def signup_volunteer(need_id: str, user_id: str, name: str) -> dict:
    """
    Add a member to a volunteer slot.
    Returns dict with keys: success (bool), need (dict|None), reason (str)
    """
    with _locks["volunteers"]:
        data = _read_raw(VOLUNTEERS_FILE)
        if not isinstance(data, list):
            return {"success": False, "need": None, "reason": "No volunteer needs found."}
        for need in data:
            if need.get("id", "").upper() == need_id.upper():
                if need.get("status") != "open":
                    return {"success": False, "need": need, "reason": "This volunteer need is already closed."}
                # Check if already signed up
                already = any(s["user_id"] == str(user_id) for s in need.get("signups", []))
                if already:
                    return {"success": False, "need": need, "reason": "You're already signed up for this!"}
                # Check slots
                if len(need.get("signups", [])) >= need.get("slots", 1):
                    return {"success": False, "need": need, "reason": "All slots are filled. Thank you for wanting to help!"}
                need.setdefault("signups", []).append({
                    "user_id":       str(user_id),
                    "name":          name,
                    "signed_up_at":  _now(),
                })
                # Auto-close if full
                if len(need["signups"]) >= need.get("slots", 1):
                    need["status"] = "full"
                _write_raw(VOLUNTEERS_FILE, data)
                return {"success": True, "need": need, "reason": ""}
        return {"success": False, "need": None, "reason": f"No volunteer need with ID {need_id}."}

def close_volunteer_need(need_id: str) -> bool:
    with _locks["volunteers"]:
        data = _read_raw(VOLUNTEERS_FILE)
        if not isinstance(data, list):
            return False
        for need in data:
            if need.get("id", "").upper() == need_id.upper():
                need["status"] = "closed"
                _write_raw(VOLUNTEERS_FILE, data)
                return True
        return False

def get_volunteer_need(need_id: str) -> dict | None:
    for n in get_all_volunteer_needs():
        if n.get("id", "").upper() == need_id.upper():
            return n
    return None


# ──────────────────────────────────────────────
# TEAMS
# ──────────────────────────────────────────────

def get_all_teams() -> list:
    with _locks["teams"]:
        data = _read_raw(TEAMS_FILE)
        return data if isinstance(data, list) else _default_teams()


def get_team(team_id: str) -> dict | None:
    for t in get_all_teams():
        if t["id"].lower() == team_id.lower():
            return t
    return None


def get_team_by_name(name: str) -> dict | None:
    name_lower = name.lower()
    for t in get_all_teams():
        if name_lower in t["name"].lower() or name_lower == t["id"].lower():
            return t
    return None


def get_team_members(team_id: str) -> list:
    """
    Returns members who belong to a team, either by explicit membership
    or by role match (auto-populated).
    """
    team = get_team(team_id)
    if not team:
        return []
    all_members = get_all_members()
    # Combine explicit members + role-matched members
    explicit_ids = set(team.get("members", []))
    role_matched = [
        m for m in all_members
        if m.get("role", "").lower() in [r.lower() for r in team.get("roles", [])]
    ]
    explicit_members = [m for m in all_members if m["user_id"] in explicit_ids]
    # Merge, deduplicate
    seen = set()
    result = []
    for m in explicit_members + role_matched:
        if m["user_id"] not in seen:
            seen.add(m["user_id"])
            result.append(m)
    return result


def add_member_to_team(team_id: str, user_id: str) -> bool:
    with _locks["teams"]:
        data = _read_raw(TEAMS_FILE)
        if not isinstance(data, list):
            return False
        for t in data:
            if t["id"].lower() == team_id.lower():
                if user_id not in t.setdefault("members", []):
                    t["members"].append(user_id)
                    _write_raw(TEAMS_FILE, data)
                return True
        return False


def remove_member_from_team(team_id: str, user_id: str) -> bool:
    with _locks["teams"]:
        data = _read_raw(TEAMS_FILE)
        if not isinstance(data, list):
            return False
        for t in data:
            if t["id"].lower() == team_id.lower():
                members = t.get("members", [])
                if user_id in members:
                    members.remove(user_id)
                    _write_raw(TEAMS_FILE, data)
                return True
        return False


def create_team(team_id: str, name: str, description: str = "", roles: list = None) -> dict:
    with _locks["teams"]:
        data = _read_raw(TEAMS_FILE)
        if not isinstance(data, list):
            data = _default_teams()
        new_team = {
            "id":          team_id.lower().replace(" ", "_"),
            "name":        name,
            "description": description,
            "roles":       roles or [],
            "members":     [],
        }
        data.append(new_team)
        _write_raw(TEAMS_FILE, data)
        return new_team


def get_member_teams(user_id: str) -> list:
    """Return all teams a member belongs to (by role or explicit)."""
    member = get_member(user_id)
    if not member:
        return []
    member_role = member.get("role", "").lower()
    result = []
    for team in get_all_teams():
        explicit = user_id in team.get("members", [])
        role_match = member_role in [r.lower() for r in team.get("roles", [])]
        if explicit or role_match:
            result.append(team)
    return result


def auto_assign_volunteers(need_id: str, count: int = 1) -> list:
    """
    Auto-assign 'count' available volunteers to a need.
    Picks from Event Team members with the 'volunteer' role who haven't signed up yet.
    Returns list of members assigned.
    """
    need = get_volunteer_need(need_id)
    if not need or need.get("status") != "open":
        return []
    already_signed = {s["user_id"] for s in need.get("signups", [])}
    candidates = [
        m for m in get_all_members()
        if m.get("role") == "volunteer" and m["user_id"] not in already_signed
    ]
    # Sort by fewest active tasks (fairest distribution)
    def task_load(m):
        return len(get_tasks_for_user(m["user_id"], status="open"))
    candidates.sort(key=task_load)
    assigned = []
    for candidate in candidates[:count]:
        result = signup_volunteer(need_id, candidate["user_id"], candidate["name"])
        if result["success"]:
            assigned.append(candidate)
    return assigned


# ──────────────────────────────────────────────
# WEEKLY MEETING
# ──────────────────────────────────────────────

def get_meeting() -> dict:
    with _locks["meeting"]:
        data = _read_raw(MEETING_FILE)
        return data if isinstance(data, dict) else _default_meeting()


def update_meeting(updates: dict) -> dict:
    with _locks["meeting"]:
        meeting = _read_raw(MEETING_FILE)
        if not isinstance(meeting, dict):
            meeting = _default_meeting()
        meeting.update(updates)
        _write_raw(MEETING_FILE, meeting)
        return meeting


def set_rsvp(user_id: str, name: str, response: str) -> dict:
    """response: 'yes', 'no', or 'maybe'"""
    with _locks["meeting"]:
        meeting = _read_raw(MEETING_FILE)
        if not isinstance(meeting, dict):
            meeting = _default_meeting()
        meeting.setdefault("rsvps", {})[str(user_id)] = {
            "name":       name,
            "response":   response,
            "updated_at": _now(),
        }
        _write_raw(MEETING_FILE, meeting)
        return meeting


def get_rsvps() -> dict:
    return get_meeting().get("rsvps", {})


def get_rsvp_summary() -> dict:
    rsvps = get_rsvps()
    yes    = [v["name"] for v in rsvps.values() if v.get("response") == "yes"]
    no     = [v["name"] for v in rsvps.values() if v.get("response") == "no"]
    maybe  = [v["name"] for v in rsvps.values() if v.get("response") == "maybe"]
    return {"yes": yes, "no": no, "maybe": maybe}


def add_agenda_item(item: str) -> list:
    with _locks["meeting"]:
        meeting = _read_raw(MEETING_FILE)
        if not isinstance(meeting, dict):
            meeting = _default_meeting()
        meeting.setdefault("agenda", []).append(item.strip())
        _write_raw(MEETING_FILE, meeting)
        return meeting["agenda"]


def clear_agenda() -> None:
    with _locks["meeting"]:
        meeting = _read_raw(MEETING_FILE)
        if isinstance(meeting, dict):
            meeting["agenda"] = []
            meeting["rsvps"] = {}
            _write_raw(MEETING_FILE, meeting)


def log_attendance(attendees: list) -> None:
    """Record who showed up. attendees = list of {user_id, name}"""
    with _locks["meeting"]:
        meeting = _read_raw(MEETING_FILE)
        if not isinstance(meeting, dict):
            return
        week = _today()
        history = meeting.setdefault("attendance", [])
        for a in attendees:
            history.append({**a, "week": week})
        # Keep last 200 records
        meeting["attendance"] = history[-200:]
        _write_raw(MEETING_FILE, meeting)


def get_attendance_history(weeks: int = 4) -> list:
    meeting = get_meeting()
    return meeting.get("attendance", [])[-weeks * 50:]


# ──────────────────────────────────────────────
# Bootstrap
# ──────────────────────────────────────────────

_ensure_data_dir()
