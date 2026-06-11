"""
commands.py — Command parser and all handler functions.

Every public function returns a string (the bot's reply) or None (no reply).
app.py calls dispatch() with the full incoming message payload.

DM support: GroupMe bots cannot natively DM. This bot simulates DMs by
opening a Direct Message via the GroupMe API (v3/direct_messages) using the
ACCESS_TOKEN. The send_dm() function in this module handles that.
"""

import logging
import re
import requests
from datetime import datetime

import data_manager as dm
from config import (
    ADMIN_USER_ID, ADMIN_NAME, ADMIN_CONTACT, ORG_NAME,
    VALID_ROLES, MAX_POLL_OPTIONS, AUTO_RESPONSE_EVENT_COUNT,
    GROUPME_API_URL, ACCESS_TOKEN,
)

logger = logging.getLogger(__name__)

DIVIDER = "─" * 28

def _header(title: str) -> str:
    return f"📋 {title}\n{DIVIDER}"

def _success(msg: str) -> str:
    return f"✅ {msg}"

def _error(msg: str) -> str:
    return f"❌ {msg}"

def _info(msg: str) -> str:
    return f"ℹ️ {msg}"


# ──────────────────────────────────────────────
# GroupMe Direct Message (DM) helper
# GroupMe bots can't DM natively, but the user token can open a DM channel.
# ──────────────────────────────────────────────

def send_dm(to_user_id: str, text: str) -> bool:
    """
    Send a private DM to a GroupMe user using the admin's access token.
    Returns True on success, False on failure.
    GroupMe creates or reopens the existing DM conversation automatically.
    """
    if not ACCESS_TOKEN or ACCESS_TOKEN == "YOUR_ACCESS_TOKEN_HERE":
        logger.warning("send_dm: ACCESS_TOKEN not configured — cannot send DM.")
        return False
    try:
        resp = requests.post(
            f"{GROUPME_API_URL}/direct_messages",
            params={"token": ACCESS_TOKEN},
            json={
                "direct_message": {
                    "source_guid": f"dm_{to_user_id}_{datetime.utcnow().timestamp()}",
                    "recipient_id": str(to_user_id),
                    "text": text,
                }
            },
            timeout=10,
        )
        if resp.status_code == 201:
            logger.info(f"DM sent to {to_user_id}")
            return True
        else:
            logger.warning(f"DM failed ({resp.status_code}): {resp.text[:200]}")
            return False
    except Exception as e:
        logger.error(f"send_dm exception: {e}")
        return False


# ──────────────────────────────────────────────
# Main dispatcher
# ──────────────────────────────────────────────

def dispatch(sender_id: str, sender_name: str, text: str) -> str | None:
    """
    Route an incoming message to the right handler.
    Returns the reply string for the group, or None (bot stays silent).
    """
    text_stripped = text.strip()

    if text_stripped.startswith("!"):
        parts = text_stripped[1:].split(None, 1)
        cmd   = parts[0].lower() if parts else ""
        args  = parts[1].strip() if len(parts) > 1 else ""
        return _route_command(sender_id, sender_name, cmd, args)

    return _auto_respond(sender_id, sender_name, text_stripped)


# ──────────────────────────────────────────────
# Command router
# ──────────────────────────────────────────────

def _route_command(sender_id: str, sender_name: str, cmd: str, args: str) -> str | None:
    is_admin = str(sender_id) == str(ADMIN_USER_ID)

    # ── Anyone commands
    command_map = {
        "help":       lambda: cmd_help(is_admin),
        "roster":     lambda: cmd_roster(),
        "tasks":      lambda: cmd_my_tasks(sender_id, sender_name),
        "schedule":   lambda: cmd_schedule(),
        "poll":       lambda: cmd_show_poll(),
        "results":    lambda: cmd_results(),
        "vote":       lambda: cmd_vote(sender_id, sender_name, args),
        "done":       lambda: cmd_done(sender_id, sender_name, args),
        "needs":      lambda: cmd_list_needs(),
        "signup":     lambda: cmd_signup(sender_id, sender_name, args),
        "digest":     lambda: cmd_digest(),
        # Teams
        "teams":      lambda: cmd_teams(),
        "myteam":     lambda: cmd_my_teams(sender_id, sender_name),
        "team":       lambda: cmd_team_detail(args),
        # Meetings
        "meeting":    lambda: cmd_meeting_info(),
        "agenda":     lambda: cmd_show_agenda(),
        "rsvp":       lambda: cmd_rsvp(sender_id, sender_name, args),
        "attendance": lambda: cmd_attendance(is_admin),
    }

    # ── Admin-only commands
    admin_map = {
        "announce":   lambda: cmd_announce(args, is_admin),
        "role":       lambda: cmd_set_role(args, is_admin),
        "assign":     lambda: cmd_assign(args, is_admin),
        "event":      lambda: cmd_add_event(args, is_admin),
        "cleartasks": lambda: cmd_clear_tasks(is_admin),
        "broadcast":  lambda: cmd_broadcast(args, is_admin),
        "closepoll":  lambda: cmd_close_poll(is_admin),
        "removeevent":lambda: cmd_remove_event(args, is_admin),
        "volunteer":   lambda: cmd_add_volunteer_need(args, is_admin),
        "closeneed":   lambda: cmd_close_need(args, is_admin),
        "autoassign":  lambda: cmd_autoassign(args, is_admin),
        "dm":          lambda: cmd_admin_dm(args, is_admin),
        "dmrole":      lambda: cmd_dm_role(args, is_admin),
        # Teams (admin)
        "addteam":     lambda: cmd_add_team(args, is_admin),
        "addtomteam":  lambda: cmd_add_to_team(args, is_admin),
        # Meeting (admin)
        "setmeeting":  lambda: cmd_set_meeting(args, is_admin),
        "addagenda":   lambda: cmd_add_agenda(args, is_admin),
        "clearmeeting":lambda: cmd_clear_meeting(is_admin),
        "logattended": lambda: cmd_log_attended(args, is_admin),
    }

    if cmd == "poll" and args.lower().startswith("create"):
        return cmd_create_poll(args[6:].strip(), is_admin)

    if cmd in command_map:
        logger.info(f"CMD [{cmd}] by {sender_name} ({sender_id})")
        return command_map[cmd]()

    if cmd in admin_map:
        logger.info(f"ADMIN CMD [{cmd}] by {sender_name} ({sender_id}) | admin={is_admin}")
        return admin_map[cmd]()

    return _error(f'Unknown command "!{cmd}". Type !help for the full list.')


# ──────────────────────────────────────────────
# ── ANYONE COMMANDS
# ──────────────────────────────────────────────

def cmd_help(is_admin: bool) -> str:
    lines = [
        _header("Steadfast Haven Hub Bot"),
        "",
        "👤 ANYONE",
        "  !help           — this menu",
        "  !roster         — full team & roles",
        "  !teams          — see all teams",
        "  !team [name]    — see a team's members",
        "  !myteam         — your team(s)",
        "  !tasks          — your open tasks",
        "  !done [#]       — mark task complete",
        "  !schedule       — upcoming events",
        "  !needs          — open volunteer needs",
        "  !signup [ID]    — sign up to volunteer",
        "  !meeting        — weekly meeting info",
        "  !agenda         — this week's agenda",
        "  !rsvp [yes/no/maybe] — RSVP to weekly meeting",
        "  !attendance     — who's coming to the meeting",
        "  !poll           — active poll",
        "  !vote [A/B/C]   — cast your vote",
        "  !results        — poll results",
        "  !digest         — full org snapshot",
    ]
    if is_admin:
        lines += [
            "",
            "🔐 ADMIN",
            "  !announce [msg]",
            "  !role @name [role]",
            "  !assign @name [task]",
            "  !event [MM/DD] [title]",
            "  !volunteer [title] | [desc] | [MM/DD] | [slots]",
            "  !autoassign [need_ID] [count]",
            "  !closeneed [ID]",
            "  !addteam [id] | [name] | [desc]",
            "  !addtomteam @name [team_id]",
            "  !setmeeting [day] | [time] | [location]",
            "  !addagenda [item]",
            "  !clearmeeting",
            "  !logattended @name1 @name2 ...",
            "  !poll create [q] | [A] | [B] | [C]",
            "  !closepoll",
            "  !cleartasks",
            "  !broadcast [role] [msg]",
            "  !dm @name [msg]",
            "  !dmrole [role] [msg]",
            "  !removeevent [id]",
        ]
    lines += ["", "We're building something real. \U0001f4aa"]
    return "\n".join(lines)


def cmd_roster() -> str:
    members = dm.get_all_members()
    if not members:
        return _info("No members yet — send a message to join the roster!")

    lines = [_header(f"Team Roster ({len(members)} members)"), ""]
    by_role: dict[str, list] = {}
    for m in members:
        role = m.get("role", "member").title()
        by_role.setdefault(role, []).append(m["name"])

    role_emoji = {
        "Admin": "⭐", "Staff": "💼", "Board": "🏛️",
        "Volunteer": "🙌", "Crew": "🎬", "Intern": "🌱",
        "Contractor": "🔧", "Partner": "🤝", "Member": "👤",
    }
    for role, names in sorted(by_role.items()):
        emoji = role_emoji.get(role, "👤")
        lines.append(f"{emoji} {role}")
        for name in sorted(names):
            lines.append(f"   • {name}")
        lines.append("")
    return "\n".join(lines).rstrip()


def cmd_my_tasks(sender_id: str, sender_name: str) -> str:
    tasks = dm.get_tasks_for_user(sender_id, status="open")
    if not tasks:
        return _success(f"No open tasks for you, {sender_name}! 🎉")

    lines = [_header(f"Your Open Tasks ({len(tasks)})"), ""]
    for t in tasks:
        lines.append(f"  #{t['id']} — {t['description']}")
        lines.append(f"       Added: {t.get('created_at', '')[:10]}")
        lines.append("")
    lines.append("Type !done [#] to complete a task.")
    return "\n".join(lines).rstrip()


def cmd_done(sender_id: str, sender_name: str, args: str) -> str:
    if not args.strip().isdigit():
        return _error("Usage: !done [task#]   Example: !done 3")
    task_id = int(args.strip())
    task = dm.complete_task(sender_id, task_id)
    if task is None:
        return _error(f"Task #{task_id} not found or doesn't belong to you.")
    return _success(f"Task #{task_id} complete! Great work, {sender_name} \U0001f4aa\n   '{task['description']}'")


def cmd_schedule() -> str:
    events = dm.get_upcoming_events(count=AUTO_RESPONSE_EVENT_COUNT)
    if not events:
        return _info("No upcoming events. Check back soon!")

    lines = [_header("Upcoming Events"), ""]
    for e in events:
        lines.append(f"📅 {e['date']} — {e['title']}")
        if e.get("description"):
            lines.append(f"     {e['description']}")
    lines += ["", "Type !schedule anytime to see this."]
    return "\n".join(lines).rstrip()


def cmd_list_needs() -> str:
    """Show all open volunteer opportunities."""
    needs = dm.get_open_volunteer_needs()
    if not needs:
        return _info("No open volunteer needs right now. Check back soon!")

    lines = [_header(f"Volunteer Opportunities ({len(needs)})"), ""]
    for n in needs:
        filled = len(n.get("signups", []))
        total  = n.get("slots", 1)
        date   = f" | {n['date']}" if n.get("date") else ""
        lines.append(f"  [{n['id']}] {n['title']}{date}")
        if n.get("description"):
            lines.append(f"       {n['description']}")
        lines.append(f"       Spots: {filled}/{total} filled")
        lines.append("")
    lines.append("Type !signup [ID] to volunteer. Example: !signup A1B2C3")
    return "\n".join(lines).rstrip()


def cmd_signup(sender_id: str, sender_name: str, args: str) -> str:
    need_id = args.strip().upper()
    if not need_id:
        return _error("Usage: !signup [ID]   Example: !signup A1B2C3\nType !needs to see open volunteer spots.")

    result = dm.signup_volunteer(need_id, sender_id, sender_name)
    if not result["success"]:
        return _error(result["reason"])

    need = result["need"]
    filled = len(need.get("signups", []))
    total  = need.get("slots", 1)

    # Send a private DM to confirm with details
    dm_text = (
        f"Hey {sender_name}! You're signed up for:\n"
        f"  {need['title']}"
        + (f"\n  When: {need['date']}" if need.get("date") else "")
        + (f"\n  {need['description']}" if need.get("description") else "")
        + f"\n\nThank you for stepping up! \U0001f4aa"
    )
    send_dm(sender_id, dm_text)

    status = " (now FULL)" if need.get("status") == "full" else f" ({filled}/{total} spots filled)"
    return _success(f"{sender_name} signed up for '{need['title']}'!{status} Check your DMs for details.")


def cmd_digest() -> str:
    """Full org snapshot — events, open tasks, volunteer needs, active poll."""
    events = dm.get_upcoming_events(count=3)
    open_tasks = dm.get_all_open_tasks()
    needs = dm.get_open_volunteer_needs()
    poll  = dm.get_poll()

    lines = [_header(f"Org Digest — {datetime.utcnow().strftime('%b %d')}"), ""]

    lines.append(f"📅 UPCOMING ({len(events)})")
    if events:
        for e in events:
            lines.append(f"   • {e['date']} — {e['title']}")
    else:
        lines.append("   No events scheduled.")
    lines.append("")

    lines.append(f"✅ OPEN TASKS ({len(open_tasks)})")
    if open_tasks:
        for t in open_tasks[:5]:
            lines.append(f"   • #{t['id']} {t['assigned_to_name']} — {t['description'][:40]}")
        if len(open_tasks) > 5:
            lines.append(f"   ...and {len(open_tasks)-5} more")
    else:
        lines.append("   No open tasks.")
    lines.append("")

    lines.append(f"🙌 VOLUNTEER NEEDS ({len(needs)})")
    if needs:
        for n in needs:
            filled = len(n.get("signups", []))
            lines.append(f"   • [{n['id']}] {n['title']} ({filled}/{n.get('slots',1)} spots)")
    else:
        lines.append("   No open needs.")
    lines.append("")

    if poll.get("active"):
        total_votes = len(poll.get("votes", {}))
        lines.append(f"🗳️ ACTIVE POLL ({total_votes} votes)")
        lines.append(f"   {poll['question']}")
        lines.append("   Type !results to see breakdown.")
    else:
        lines.append("🗳️ No active poll.")

    return "\n".join(lines)


def cmd_show_poll() -> str:
    poll = dm.get_poll()
    if not poll.get("active") or not poll.get("question"):
        return _info("No active poll right now.")

    lines = [_header("Active Poll"), "", f"❓ {poll['question']}", ""]
    for i, opt in enumerate(poll["options"]):
        lines.append(f"  {chr(65+i)}. {opt}")
    total = len(poll.get("votes", {}))
    lines += ["", f"🗳️ {total} vote(s) so far.", "Type !vote [letter] to vote. Example: !vote A"]
    return "\n".join(lines)


def cmd_vote(sender_id: str, sender_name: str, args: str) -> str:
    poll = dm.get_poll()
    if not poll.get("active"):
        return _error("No active poll right now.")
    choice = args.strip().upper()
    if not choice or len(choice) != 1 or not choice.isalpha():
        return _error("Usage: !vote [letter]   Example: !vote A")
    idx = ord(choice) - 65
    if not dm.cast_vote(sender_id, idx):
        return _error(f'"{choice}" is not a valid option. Type !poll to see choices.')
    option_text = poll["options"][idx]
    return _success(f'Your vote for "{option_text}" is locked in, {sender_name}! 🗳️')


def cmd_results() -> str:
    results = dm.get_poll_results()
    if not results:
        return _info("No poll data yet.")

    lines = [_header("Poll Results"), "", f"❓ {results['question']}", ""]
    total = results["total"]
    for i, opt in enumerate(results["options"]):
        letter = chr(65+i)
        count  = results["tally"].get(i, 0)
        pct    = round(count / total * 100) if total > 0 else 0
        bar    = "█" * (pct // 10) + "░" * (10 - pct // 10)
        lines.append(f"  {letter}. {opt}")
        lines.append(f"     {bar} {count} ({pct}%)")
    lines += ["", f"Total votes: {total}"]
    if not results.get("active"):
        lines.append("🔒 Poll closed.")
    return "\n".join(lines)


# ──────────────────────────────────────────────
# ── ADMIN COMMANDS
# ──────────────────────────────────────────────

def _require_admin(is_admin: bool) -> str | None:
    if not is_admin:
        return _error("Admin only. 🔐")
    return None


def cmd_announce(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    if not args.strip():
        return _error("Usage: !announce [message]")
    return (
        f"📣 ANNOUNCEMENT\n"
        f"{DIVIDER}\n"
        f"{args.strip()}\n"
        f"{DIVIDER}\n"
        f"— Steadfast Haven Hub"
    )


def cmd_set_role(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        return _error("Usage: !role @name [role]\nValid: " + ", ".join(VALID_ROLES))
    name_query = parts[0].lstrip("@")
    new_role   = parts[1].lower().strip()
    if new_role not in VALID_ROLES:
        return _error(f'"{new_role}" is not valid.\nChoose from: {", ".join(VALID_ROLES)}')
    member = dm.find_member_by_name(name_query)
    if not member:
        return _error(f'No member matching "{name_query}". They need to send a message first.')
    dm.set_member_role(member["user_id"], new_role)
    return _success(f'{member["name"]} is now {new_role.title()}.')


def cmd_assign(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        return _error("Usage: !assign @name [task description]")
    name_query  = parts[0].lstrip("@")
    description = parts[1].strip()
    member = dm.find_member_by_name(name_query)
    if not member:
        return _error(f'No member matching "{name_query}".')
    task = dm.add_task(member["user_id"], member["name"], description)
    # DM the person privately so they get a notification
    send_dm(
        member["user_id"],
        f"Hey {member['name']}! You have a new task assigned:\n"
        f"  #{task['id']} — {description}\n\n"
        f"Reply !done {task['id']} in the group chat when you're finished."
    )
    return (
        f"📌 Task #{task['id']} assigned to {member['name']}\n"
        f"   '{description}'\n"
        f"They've been notified by DM."
    )


def cmd_add_event(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        return _error("Usage: !event [MM/DD] [title]\nExample: !event 07/15 Community Showcase")
    date_str = parts[0].strip()
    rest     = parts[1].strip()
    if "|" in rest:
        title, description = rest.split("|", 1)
        title, description = title.strip(), description.strip()
    else:
        title, description = rest, ""
    if not re.match(r"^\d{1,2}/\d{1,2}$", date_str):
        return _error(f'Date "{date_str}" should be MM/DD, e.g. 07/15')
    event = dm.add_event(date_str, title, description)
    return _success(f'Event added!\n   📅 {date_str} — {title}\n   ID: {event["id"]}')


def cmd_add_volunteer_need(args: str, is_admin: bool) -> str:
    """
    Usage: !volunteer [title] | [description] | [MM/DD] | [slots]
    The description, date, and slots are optional.
    Example: !volunteer Set Up Stage | Arrive at 9AM | 06/21 | 5
    """
    if err := _require_admin(is_admin): return err
    if not args.strip():
        return _error(
            "Usage: !volunteer [title] | [description] | [MM/DD] | [slots]\n"
            "Example: !volunteer Set Up Stage | Arrive at 9AM | 06/21 | 4"
        )
    parts = [p.strip() for p in args.split("|")]
    title       = parts[0] if len(parts) > 0 else ""
    description = parts[1] if len(parts) > 1 else ""
    date_str    = parts[2] if len(parts) > 2 else ""
    try:
        slots = int(parts[3]) if len(parts) > 3 else 1
    except ValueError:
        slots = 1

    if not title:
        return _error("Volunteer need must have a title.")

    need = dm.add_volunteer_need(title, description, date_str, slots)
    return (
        f"🙌 Volunteer need posted!\n"
        f"   [{need['id']}] {title}"
        + (f" | {date_str}" if date_str else "")
        + f"\n   {slots} spot(s) available\n"
        f"Members can sign up with: !signup {need['id']}"
    )


def cmd_close_need(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    need_id = args.strip().upper()
    if not need_id:
        return _error("Usage: !closeneed [ID]")
    if dm.close_volunteer_need(need_id):
        return _success(f"Volunteer need {need_id} closed.")
    return _error(f"No volunteer need found with ID {need_id}.")


def cmd_create_poll(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    if "|" not in args:
        return _error(
            "Usage: !poll create [question] | [A] | [B] | [C]\n"
            "Example: !poll create Best meeting day? | Monday | Wednesday | Friday"
        )
    parts    = [p.strip() for p in args.split("|")]
    question = parts[0]
    options  = parts[1:]
    if len(options) < 2:
        return _error("Polls need at least 2 options.")
    if len(options) > MAX_POLL_OPTIONS:
        return _error(f"Max {MAX_POLL_OPTIONS} options.")
    if not question:
        return _error("Poll question can't be empty.")
    dm.create_poll(question, options)
    lines = [_header("New Poll! 🗳️"), "", f"❓ {question}", ""]
    for i, opt in enumerate(options):
        lines.append(f"  {chr(65+i)}. {opt}")
    lines += ["", "Type !vote [letter] to vote!"]
    return "\n".join(lines)


def cmd_close_poll(is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    if not dm.get_poll().get("active"):
        return _info("No active poll to close.")
    dm.close_poll()
    return "🔒 Poll closed! Final results:\n\n" + cmd_results()


def cmd_clear_tasks(is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    count = dm.clear_completed_tasks()
    return _success(f"Cleared {count} completed task(s). 🧹")


def cmd_remove_event(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    event_id = args.strip()
    if not event_id:
        return _error("Usage: !removeevent [id]")
    if dm.remove_event(event_id):
        return _success(f"Event {event_id} removed.")
    return _error(f"No event with ID {event_id}.")


def cmd_broadcast(args: str, is_admin: bool) -> str:
    """Posts a group-visible message calling out a specific role."""
    if err := _require_admin(is_admin): return err
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        return _error("Usage: !broadcast [role] [message]")
    role, message = parts[0].lower().strip(), parts[1].strip()
    members = dm.get_members_by_role(role)
    if not members:
        return _error(f'No members with role "{role}".')
    names = ", ".join(m["name"] for m in members)
    return (
        f"📢 {role.title()}s — heads up:\n"
        f"{DIVIDER}\n"
        f"{message}\n"
        f"{DIVIDER}\n"
        f"👥 {names}"
    )


def cmd_admin_dm(args: str, is_admin: bool) -> str:
    """
    !dm @name [message] — privately DM a specific member.
    Sends from the admin's GroupMe account (via ACCESS_TOKEN).
    """
    if err := _require_admin(is_admin): return err
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        return _error("Usage: !dm @name [message]")
    name_query = parts[0].lstrip("@")
    message    = parts[1].strip()
    member = dm.find_member_by_name(name_query)
    if not member:
        return _error(f'No member matching "{name_query}".')
    ok = send_dm(member["user_id"], message)
    if ok:
        return _success(f"DM sent to {member['name']}. (Only you see this confirmation.)")
    return _error(f"DM to {member['name']} failed. Check ACCESS_TOKEN in config.")


def cmd_dm_role(args: str, is_admin: bool) -> str:
    """
    !dmrole [role] [message] — privately DM every member with that role.
    """
    if err := _require_admin(is_admin): return err
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        return _error("Usage: !dmrole [role] [message]\nExample: !dmrole volunteer Volunteer meeting is Saturday at 10AM!")
    role, message = parts[0].lower().strip(), parts[1].strip()
    members = dm.get_members_by_role(role)
    if not members:
        return _error(f'No members with role "{role}".')
    sent, failed = 0, 0
    for m in members:
        ok = send_dm(m["user_id"], f"Hey {m['name']}!\n\n{message}")
        if ok:
            sent += 1
        else:
            failed += 1
    result = f"DMs sent to {sent} {role}(s)."
    if failed:
        result += f" ({failed} failed — check ACCESS_TOKEN.)"
    return _success(result)


# ──────────────────────────────────────────────
# ── TEAM COMMANDS
# ──────────────────────────────────────────────

def cmd_teams() -> str:
    teams = dm.get_all_teams()
    if not teams:
        return _info("No teams set up yet.")

    lines = [_header(f"Organization Teams ({len(teams)})"), ""]
    team_emoji = {
        "events": "🎪", "media": "🎬", "outreach": "🤝",
        "ops": "⚙️", "board": "🏛️",
    }
    for t in teams:
        emoji  = team_emoji.get(t["id"], "👥")
        members = dm.get_team_members(t["id"])
        lines.append(f"{emoji} {t['name']} ({len(members)} members)")
        if t.get("description"):
            lines.append(f"   {t['description']}")
        lines.append(f"   Type !team {t['id']} to see members")
        lines.append("")
    return "\n".join(lines).rstrip()


def cmd_team_detail(args: str) -> str:
    query = args.strip()
    if not query:
        return _error("Usage: !team [team name or id]\nExample: !team events")
    team = dm.get_team_by_name(query)
    if not team:
        return _error(f'No team found matching "{query}". Type !teams to see all.')

    members = dm.get_team_members(team["id"])
    lines = [_header(f"{team['name']}"), ""]
    if team.get("description"):
        lines.append(f"{team['description']}")
        lines.append("")
    if members:
        lines.append(f"👥 Members ({len(members)}):")
        for m in sorted(members, key=lambda x: x["name"]):
            role = m.get("role", "member").title()
            lines.append(f"   • {m['name']} ({role})")
    else:
        lines.append("No members yet.")
    if team.get("roles"):
        lines.append(f"\nAuto-includes: {', '.join(team['roles'])}")
    return "\n".join(lines)


def cmd_my_teams(sender_id: str, sender_name: str) -> str:
    teams = dm.get_member_teams(sender_id)
    if not teams:
        member = dm.get_member(sender_id)
        role = member.get("role", "member") if member else "member"
        return _info(
            f"You're not on a team yet, {sender_name}.\n"
            f"Your role ({role}) will auto-add you once a team is configured for it.\n"
            f"Ask the admin to add you with !addtomteam."
        )
    lines = [_header(f"Your Teams, {sender_name}"), ""]
    for t in teams:
        members = dm.get_team_members(t["id"])
        lines.append(f"  \U0001f465 {t['name']} ({len(members)} members)")
        if t.get("description"):
            lines.append(f"     {t['description']}")
        lines.append("")
    return "\n".join(lines).rstrip()


def cmd_add_team(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    # !addteam [id] | [name] | [description]
    parts = [p.strip() for p in args.split("|")]
    if len(parts) < 2:
        return _error("Usage: !addteam [id] | [name] | [description]\nExample: !addteam arts | Arts Team | Manages arts programming")
    team_id     = parts[0].lower().replace(" ", "_")
    name        = parts[1]
    description = parts[2] if len(parts) > 2 else ""
    team = dm.create_team(team_id, name, description)
    return _success(f"Team '{team['name']}' created!\n   ID: {team['id']}\n   Add members with !addtomteam @name {team['id']}")


def cmd_add_to_team(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        return _error("Usage: !addtomteam @name [team_id]")
    name_query, team_id = parts[0].lstrip("@"), parts[1].strip()
    member = dm.find_member_by_name(name_query)
    if not member:
        return _error(f'No member matching "{name_query}".')
    team = dm.get_team(team_id)
    if not team:
        return _error(f'No team "{team_id}". Type !teams to see all.')
    dm.add_member_to_team(team_id, member["user_id"])
    return _success(f"{member['name']} added to {team['name']}!")


def cmd_autoassign(args: str, is_admin: bool) -> str:
    """Auto-assign available volunteers to a need based on role + task load."""
    if err := _require_admin(is_admin): return err
    parts = args.strip().split()
    if not parts:
        return _error("Usage: !autoassign [need_ID] [count]\nExample: !autoassign A1B2C3 3")
    need_id = parts[0].upper()
    try:
        count = int(parts[1]) if len(parts) > 1 else 1
    except ValueError:
        count = 1

    need = dm.get_volunteer_need(need_id)
    if not need:
        return _error(f"No volunteer need with ID {need_id}.")

    assigned = dm.auto_assign_volunteers(need_id, count)
    if not assigned:
        return _info(
            f"No unassigned volunteers available for [{need_id}].\n"
            f"All volunteers may already be signed up, or there are none with the 'volunteer' role yet."
        )

    lines = [_success(f"Auto-assigned {len(assigned)} volunteer(s) to '{need['title']}':"), ""]
    for m in assigned:
        lines.append(f"   • {m['name']}")
        # DM them the details
        send_dm(
            m["user_id"],
            f"Hey {m['name']}! You've been added to volunteer for:\n"
            f"  {need['title']}"
            + (f"\n  When: {need['date']}" if need.get("date") else "")
            + (f"\n  {need['description']}" if need.get("description") else "")
            + f"\n\nThank you for helping out! \U0001f4aa Reply in the group chat if you have questions."
        )
    lines.append("\nThey've each been DM'd with the details.")
    return "\n".join(lines)


# ──────────────────────────────────────────────
# ── MEETING COMMANDS
# ──────────────────────────────────────────────

def cmd_meeting_info() -> str:
    meeting = dm.get_meeting()
    summary = dm.get_rsvp_summary()
    yes_count = len(summary.get("yes", []))
    agenda = meeting.get("agenda", [])

    lines = [
        _header("Weekly Meeting"),
        "",
        f"\U0001f4c5 Every {meeting['day'].title()}",
        f"\U0001f553 {meeting['time']}",
        f"\U0001f4cd {meeting['location']}",
        "",
        f"\U0001f4cb {len(agenda)} agenda item(s)",
        f"✅ {yes_count} RSVP(s) so far",
        "",
        "Type !agenda to see the agenda.",
        "Type !rsvp yes/no/maybe to RSVP.",
    ]
    return "\n".join(lines)


def cmd_show_agenda() -> str:
    meeting = dm.get_meeting()
    agenda  = meeting.get("agenda", [])

    lines = [
        _header(f"Meeting Agenda — {meeting['day'].title()}s @ {meeting['time']}"),
        f"\U0001f4cd {meeting['location']}",
        "",
    ]
    if agenda:
        for i, item in enumerate(agenda, 1):
            lines.append(f"  {i}. {item}")
    else:
        lines.append("  No agenda items yet.")
        lines.append("  Admin can add items with !addagenda [item]")
    lines += ["", "RSVP with !rsvp yes (or no / maybe)"]
    return "\n".join(lines)


def cmd_rsvp(sender_id: str, sender_name: str, args: str) -> str:
    response = args.strip().lower()
    if response not in ("yes", "no", "maybe"):
        return _error("Usage: !rsvp yes | !rsvp no | !rsvp maybe")
    dm.set_rsvp(sender_id, sender_name, response)
    meeting = dm.get_meeting()
    emoji   = {"yes": "\U0001f44d", "no": "\U0001f44e", "maybe": "\U0001f914"}[response]
    return (
        f"{emoji} {sender_name} RSVP'd {response.upper()} for the {meeting['day'].title()} meeting!\n"
        f"   {meeting['time']} at {meeting['location']}\n"
        f"Type !attendance to see the full RSVP list."
    )


def cmd_attendance(is_admin: bool) -> str:
    meeting = dm.get_meeting()
    summary = dm.get_rsvp_summary()
    yes    = summary.get("yes", [])
    no     = summary.get("no", [])
    maybe  = summary.get("maybe", [])

    lines = [
        _header(f"RSVP — {meeting['day'].title()} Meeting"),
        f"\U0001f553 {meeting['time']}  \U0001f4cd {meeting['location']}",
        "",
        f"\U0001f44d COMING ({len(yes)})",
    ]
    if yes:
        for name in yes:
            lines.append(f"   • {name}")
    else:
        lines.append("   None yet")
    lines += [f"\n\U0001f914 MAYBE ({len(maybe)})"]
    if maybe:
        for name in maybe:
            lines.append(f"   • {name}")
    else:
        lines.append("   None")
    lines += [f"\n\U0001f44e NOT COMING ({len(no)})"]
    if no:
        for name in no:
            lines.append(f"   • {name}")
    else:
        lines.append("   None")
    lines += ["", "RSVP with !rsvp yes / no / maybe"]
    return "\n".join(lines)


def cmd_set_meeting(args: str, is_admin: bool) -> str:
    """!setmeeting [day] | [time] | [location]"""
    if err := _require_admin(is_admin): return err
    parts = [p.strip() for p in args.split("|")]
    if len(parts) < 3:
        return _error("Usage: !setmeeting [day] | [time] | [location]\nExample: !setmeeting Thursday | 7:00 PM | Community Center, Room B")
    day, time_str, location = parts[0].lower(), parts[1], parts[2]
    dm.update_meeting({"day": day, "time": time_str, "location": location})
    return _success(
        f"Weekly meeting updated!\n"
        f"   \U0001f4c5 Every {day.title()}\n"
        f"   \U0001f553 {time_str}\n"
        f"   \U0001f4cd {location}"
    )


def cmd_add_agenda(args: str, is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    item = args.strip()
    if not item:
        return _error("Usage: !addagenda [agenda item]")
    agenda = dm.add_agenda_item(item)
    return _success(f"Agenda item #{len(agenda)} added: '{item}'")


def cmd_clear_meeting(is_admin: bool) -> str:
    if err := _require_admin(is_admin): return err
    dm.clear_agenda()
    return _success("Meeting agenda and RSVPs cleared for the new week. \U0001f9f9")


def cmd_log_attended(args: str, is_admin: bool) -> str:
    """!logattended @name1 @name2 ... — log who physically showed up."""
    if err := _require_admin(is_admin): return err
    names = [n.lstrip("@") for n in args.strip().split()]
    if not names:
        return _error("Usage: !logattended @name1 @name2 ...")
    attendees = []
    not_found = []
    for name in names:
        member = dm.find_member_by_name(name)
        if member:
            attendees.append({"user_id": member["user_id"], "name": member["name"]})
        else:
            not_found.append(name)
    if attendees:
        dm.log_attendance(attendees)
    lines = [_success(f"Attendance logged for {len(attendees)} member(s).")]
    if attendees:
        for a in attendees:
            lines.append(f"   \U0001f4cc {a['name']}")
    if not_found:
        lines.append(f"\n⚠️ Not found: {', '.join(not_found)}")
    return "\n".join(lines)


# ──────────────────────────────────────────────
# ── AUTO-RESPONSES (no ! prefix needed)
# ──────────────────────────────────────────────

_AUTO_RULES = [
    (
        ["schedule", "when is", "when's", "what's coming up", "what is coming up",
         "next event", "what's next", "upcoming"],
        lambda sid, sname, text: cmd_schedule(),
    ),
    (
        ["who's in charge", "whos in charge", "who is in charge",
         "contact info", "who do i contact", "who should i contact",
         "who runs this", "point of contact"],
        lambda sid, sname, text: _contact_card(),
    ),
    (
        ["volunteer", "how can i help", "how can i get involved",
         "i want to help", "i want to volunteer", "sign me up"],
        lambda sid, sname, text: cmd_list_needs(),
    ),
    (
        ["what's my task", "what are my tasks", "what do i need to do"],
        lambda sid, sname, text: cmd_my_tasks(sid, sname),
    ),
    (
        ["when is the meeting", "what time is the meeting", "where is the meeting",
         "weekly meeting", "when do we meet", "where do we meet"],
        lambda sid, sname, text: cmd_meeting_info(),
    ),
    (
        ["i'll be there", "i'll come", "i'll be at the meeting", "i'm coming",
         "count me in", "i'll make it"],
        lambda sid, sname, text: cmd_rsvp(sid, sname, "yes"),
    ),
    (
        ["can't make it", "i can't come", "won't be there", "i'll miss the meeting"],
        lambda sid, sname, text: cmd_rsvp(sid, sname, "no"),
    ),
    (
        ["what team", "my team", "which team am i on"],
        lambda sid, sname, text: cmd_my_teams(sid, sname),
    ),
    (
        ["help me", "i need help", "how does this work"],
        lambda sid, sname, text: cmd_help(False),
    ),
]


def _auto_respond(sender_id: str, sender_name: str, text: str) -> str | None:
    lower = text.lower()
    for triggers, handler in _AUTO_RULES:
        if any(t in lower for t in triggers):
            logger.info(f"AUTO-RESPONSE triggered: '{text[:60]}'")
            return handler(sender_id, sender_name, text)
    return None


def _contact_card() -> str:
    lines = [
        "👋 Here's who to reach out to:",
        DIVIDER,
        "⭐ Steadfast Haven Leadership",
    ]
    if ADMIN_CONTACT:
        lines.append(f"📧 {ADMIN_CONTACT}")
    lines += [
        DIVIDER,
        "Type !help to see everything the bot can do!",
    ]
    return "\n".join(lines)
