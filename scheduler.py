"""
scheduler.py — All automated bot jobs.

Automated posts (Eastern Time):
  • Mon  9:00 AM — Weekly events preview
  • Wed  9:00 AM — Mid-week volunteer callout (posts open needs + who signed up)
  • Daily 8:00 AM — Today's event reminder
  • Daily 8:05 AM — 3-day advance event reminder (volunteer callout if event in 3 days)
  • Sun  6:00 PM — Weekly digest (events + open tasks + volunteer needs)

One-time jobs can be scheduled via add_one_time_announcement().
"""

import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

import data_manager as dm
from config import MEETING_DAY, DAY_CRON

logger = logging.getLogger(__name__)

# send_fn is injected by app.py so this module doesn't import from app
_send: callable = None

def _post(text: str):
    if _send and text:
        _send(text)


# ──────────────────────────────────────────────
# Job functions
# ──────────────────────────────────────────────

def _weekly_schedule_post():
    """Every Monday 9AM — preview the week's upcoming events."""
    events = dm.get_upcoming_events(count=3)
    needs  = dm.get_open_volunteer_needs()

    lines = [
        "Good morning, team! \U0001f31e Here's what's on deck this week:",
        "",
    ]
    if events:
        lines.append("📅 COMING UP")
        for e in events:
            lines.append(f"   • {e['date']} — {e['title']}")
            if e.get("description"):
                lines.append(f"     {e['description']}")
    else:
        lines.append("📅 Nothing scheduled yet — stay tuned.")

    lines.append("")

    if needs:
        lines.append("🙌 WE NEED VOLUNTEERS")
        for n in needs[:3]:
            filled = len(n.get("signups", []))
            total  = n.get("slots", 1)
            lines.append(f"   [{n['id']}] {n['title']} — {filled}/{total} spots filled")
        lines.append("   Type !signup [ID] to help out!")
    else:
        lines.append("🙌 No open volunteer needs — you're all covered!")

    lines += ["", "Let's make it a great week. \U0001f4aa — Steadfast Haven Hub"]
    _post("\n".join(lines))
    logger.info("Scheduled: weekly_schedule_post")


def _midweek_volunteer_callout():
    """Every Wednesday 9AM — push volunteer needs and call names of who signed up."""
    needs = dm.get_open_volunteer_needs()
    if not needs:
        return  # Nothing to push

    lines = [
        "Midweek check-in! \U0001f4cb We still need volunteers — can you step up?",
        "",
        "🙌 OPEN VOLUNTEER SPOTS",
    ]
    for n in needs:
        signups = n.get("signups", [])
        filled  = len(signups)
        total   = n.get("slots", 1)
        date    = f" | {n['date']}" if n.get("date") else ""
        lines.append(f"   [{n['id']}] {n['title']}{date}")
        lines.append(f"   Spots: {filled}/{total} filled")
        if signups:
            names = ", ".join(s["name"] for s in signups)
            lines.append(f"   Signed up: {names} ❤️")
        lines.append("")

    lines += [
        "Type !signup [ID] to claim a spot.",
        "Every hand counts. — Steadfast Haven Hub",
    ]
    _post("\n".join(lines))
    logger.info("Scheduled: midweek_volunteer_callout")


def _daily_event_reminder():
    """Every day 8AM — alert if there's an event TODAY."""
    today_variants = [
        datetime.utcnow().strftime("%-m/%-d"),   # 7/15
        datetime.utcnow().strftime("%m/%d"),       # 07/15
    ]
    todays = [
        e for e in dm.get_all_events()
        if e.get("date") in today_variants
    ]
    if not todays:
        return

    lines = ["⏰ EVENT TODAY — here's what's happening:", ""]
    for e in todays:
        lines.append(f"   \U0001f4cc {e['title']}")
        if e.get("description"):
            lines.append(f"      {e['description']}")

    # Show who's volunteering for this event
    for e in todays:
        needs = [n for n in dm.get_all_volunteer_needs() if n.get("title") == e["title"]]
        for n in needs:
            if n.get("signups"):
                names = ", ".join(s["name"] for s in n["signups"])
                lines.append(f"   \U0001f44f Volunteers: {names}")

    lines += ["", "See you there! — Steadfast Haven Hub"]
    _post("\n".join(lines))
    logger.info("Scheduled: daily_event_reminder")


def _three_day_volunteer_push():
    """Every day 8:05AM — if an event is 3 days away, push a volunteer callout."""
    target_date = (datetime.utcnow() + timedelta(days=3)).date()
    target_variants = [
        target_date.strftime("%-m/%-d"),
        target_date.strftime("%m/%d"),
    ]

    upcoming = [
        e for e in dm.get_all_events()
        if e.get("date") in target_variants
    ]
    if not upcoming:
        return

    open_needs = dm.get_open_volunteer_needs()
    # Filter volunteer needs related to these events (by title match)
    related_needs = [
        n for n in open_needs
        if any(e["title"].lower() in n["title"].lower() or
               n["title"].lower() in e["title"].lower()
               for e in upcoming)
    ] or open_needs[:2]  # fallback: show any open needs

    if not related_needs:
        return

    lines = [
        "\U0001f6a8 3 DAYS AWAY — we need your help!",
        "",
    ]
    for e in upcoming:
        lines.append(f"   \U0001f4c5 {e['title']} is on {e['date']}")
    lines.append("")
    lines.append("🙌 Still need volunteers:")
    for n in related_needs:
        filled = len(n.get("signups", []))
        total  = n.get("slots", 1)
        lines.append(f"   [{n['id']}] {n['title']} — {total - filled} spot(s) left")
    lines += [
        "",
        "Reply !signup [ID] right now — it takes 2 seconds.",
        "Your community is counting on you. \U0001f4aa",
    ]
    _post("\n".join(lines))
    logger.info("Scheduled: three_day_volunteer_push")


def _meeting_rsvp_reminder():
    """
    Posts 2 days before the weekly meeting asking people to RSVP.
    E.g. if meeting is Thursday, this fires Tuesday at 10AM.
    """
    meeting = dm.get_meeting()
    summary = dm.get_rsvp_summary()
    yes_count = len(summary.get("yes", []))
    agenda    = meeting.get("agenda", [])

    lines = [
        f"\U0001f4e3 Weekly meeting is this {meeting['day'].title()}!",
        f"   \U0001f553 {meeting['time']}  \U0001f4cd {meeting['location']}",
        "",
    ]
    if agenda:
        lines.append("\U0001f4cb On the agenda:")
        for item in agenda[:4]:
            lines.append(f"   • {item}")
        if len(agenda) > 4:
            lines.append(f"   ...and {len(agenda)-4} more items")
        lines.append("")

    # Check for open volunteer needs — remind people to sign up before meeting
    needs = dm.get_open_volunteer_needs()
    if needs:
        lines.append("🙌 Before you come, we still need volunteers:")
        for n in needs[:2]:
            filled = len(n.get("signups", []))
            total  = n.get("slots", 1)
            lines.append(f"   [{n['id']}] {n['title']} — {total-filled} spot(s) left")
        lines.append("   Type !signup [ID] to claim a spot!")
        lines.append("")

    lines += [
        f"\U0001f4ca {yes_count} RSVP(s) so far.",
        "Type !rsvp yes (or no / maybe) to let us know if you're coming.",
    ]
    _post("\n".join(lines))
    logger.info("Scheduled: meeting_rsvp_reminder")


def _meeting_day_reminder():
    """
    Posts the morning of the meeting day.
    Calls out who said yes, posts the agenda, and nudges non-respondents.
    """
    meeting = dm.get_meeting()
    summary = dm.get_rsvp_summary()
    yes   = summary.get("yes", [])
    maybe = summary.get("maybe", [])
    needs = dm.get_open_volunteer_needs()
    agenda = meeting.get("agenda", [])

    lines = [
        f"\U0001f6a8 MEETING TODAY — {meeting['day'].title()}!",
        f"\U0001f553 {meeting['time']}  \U0001f4cd {meeting['location']}",
        "",
    ]
    if agenda:
        lines.append("\U0001f4cb Today's Agenda:")
        for i, item in enumerate(agenda, 1):
            lines.append(f"   {i}. {item}")
        lines.append("")

    if yes:
        lines.append(f"\U0001f44d See you there: {', '.join(yes)}")
    if maybe:
        lines.append(f"\U0001f914 Still deciding: {', '.join(maybe)}")
    lines.append("")

    if needs:
        lines.append("🙌 Last chance — volunteer spots still open:")
        for n in needs[:2]:
            lines.append(f"   [{n['id']}] {n['title']} — !signup {n['id']}")
        lines.append("")

    lines += [
        "Show up ready to build. See you soon! \U0001f4aa",
        "— Steadfast Haven Hub",
    ]
    _post("\n".join(lines))
    logger.info("Scheduled: meeting_day_reminder")


def _post_meeting_clear():
    """
    Fires the night of the meeting to wrap up and clear RSVPs for next week.
    """
    meeting  = dm.get_meeting()
    summary  = dm.get_rsvp_summary()
    yes      = summary.get("yes", [])

    lines = [
        f"Thanks for a great meeting, team! \U0001f64c",
        "",
    ]
    if yes:
        lines.append(f"\U0001f44f Big thanks to everyone who came: {', '.join(yes)}")
        lines.append("")

    # Show any tasks that were assigned recently (last few)
    open_tasks = dm.get_all_open_tasks()
    if open_tasks:
        lines.append(f"✅ You have {len(open_tasks)} open task(s) — don't forget to check !tasks")
        lines.append("")

    lines += [
        "RSVPs cleared for next week. Type !rsvp yes when you're ready.",
        "— Steadfast Haven Hub",
    ]
    _post("\n".join(lines))
    # Clear RSVPs and agenda so the slate is fresh
    dm.clear_agenda()
    logger.info("Scheduled: post_meeting_clear")


def _sunday_weekly_digest():
    """Every Sunday 6PM — full org snapshot for the week ahead."""
    events    = dm.get_upcoming_events(count=5)
    open_tasks = dm.get_all_open_tasks()
    needs      = dm.get_open_volunteer_needs()
    poll       = dm.get_poll()

    lines = [
        "\U0001f4cb WEEKLY DIGEST — Steadfast Haven Hub",
        "─" * 28,
        "",
    ]

    lines.append(f"📅 UPCOMING EVENTS ({len(events)})")
    if events:
        for e in events:
            lines.append(f"   • {e['date']} — {e['title']}")
    else:
        lines.append("   None scheduled.")
    lines.append("")

    lines.append(f"✅ OPEN TASKS ({len(open_tasks)})")
    if open_tasks:
        for t in open_tasks[:6]:
            lines.append(f"   • {t['assigned_to_name']} — {t['description'][:45]}")
        if len(open_tasks) > 6:
            lines.append(f"   ...and {len(open_tasks)-6} more")
    else:
        lines.append("   All clear!")
    lines.append("")

    lines.append(f"🙌 VOLUNTEER NEEDS ({len(needs)})")
    if needs:
        for n in needs:
            filled = len(n.get("signups", []))
            total  = n.get("slots", 1)
            lines.append(f"   [{n['id']}] {n['title']} — {total - filled} spot(s) open")
        lines.append("   Type !signup [ID] to claim a spot.")
    else:
        lines.append("   All covered — thank you, team!")
    lines.append("")

    if poll.get("active"):
        votes = len(poll.get("votes", {}))
        lines.append(f"🗳️ ACTIVE POLL — {votes} vote(s) cast")
        lines.append(f"   {poll['question']}")
        lines.append("   Type !vote [letter] before it closes!")
    lines += ["", "Have a great week. \U0001f4aa — Steadfast Haven Hub"]

    _post("\n".join(lines))
    logger.info("Scheduled: sunday_weekly_digest")


# ──────────────────────────────────────────────
# Scheduler setup
# ──────────────────────────────────────────────

def build_scheduler(send_fn: callable) -> BackgroundScheduler:
    """
    Create and start the background scheduler.
    send_fn: the send_message function from app.py (avoids circular imports).
    """
    global _send
    _send = send_fn

    scheduler = BackgroundScheduler(timezone="America/New_York")

    # ── General org jobs
    scheduler.add_job(
        _weekly_schedule_post,
        trigger=CronTrigger(day_of_week="mon", hour=9, minute=0),
        id="weekly_schedule", replace_existing=True, misfire_grace_time=600,
    )
    scheduler.add_job(
        _midweek_volunteer_callout,
        trigger=CronTrigger(day_of_week="wed", hour=9, minute=0),
        id="midweek_volunteer", replace_existing=True, misfire_grace_time=600,
    )
    scheduler.add_job(
        _daily_event_reminder,
        trigger=CronTrigger(hour=8, minute=0),
        id="daily_reminder", replace_existing=True, misfire_grace_time=600,
    )
    scheduler.add_job(
        _three_day_volunteer_push,
        trigger=CronTrigger(hour=8, minute=5),
        id="three_day_push", replace_existing=True, misfire_grace_time=600,
    )
    scheduler.add_job(
        _sunday_weekly_digest,
        trigger=CronTrigger(day_of_week="sun", hour=18, minute=0),
        id="sunday_digest", replace_existing=True, misfire_grace_time=600,
    )

    # ── Weekly meeting jobs
    # Figure out the cron day for "2 days before meeting" for RSVP reminder
    meeting_cron = DAY_CRON.get(MEETING_DAY, "thu")
    # Map each day to the day 2 days before
    _two_days_before = {
        "mon": "sat", "tue": "sun", "wed": "mon", "thu": "tue",
        "fri": "wed", "sat": "thu", "sun": "fri",
    }
    rsvp_reminder_day = _two_days_before.get(meeting_cron, "tue")

    # RSVP reminder — 2 days before meeting, 10AM
    scheduler.add_job(
        _meeting_rsvp_reminder,
        trigger=CronTrigger(day_of_week=rsvp_reminder_day, hour=10, minute=0),
        id="meeting_rsvp_reminder", replace_existing=True, misfire_grace_time=600,
    )

    # Meeting day morning push — 8AM on meeting day
    scheduler.add_job(
        _meeting_day_reminder,
        trigger=CronTrigger(day_of_week=meeting_cron, hour=8, minute=0),
        id="meeting_day_reminder", replace_existing=True, misfire_grace_time=600,
    )

    # Post-meeting wrap + RSVP clear — 10PM on meeting day
    scheduler.add_job(
        _post_meeting_clear,
        trigger=CronTrigger(day_of_week=meeting_cron, hour=22, minute=0),
        id="post_meeting_clear", replace_existing=True, misfire_grace_time=600,
    )

    logger.info(
        f"Scheduler ready — Meeting: {MEETING_DAY} | RSVP reminder: {rsvp_reminder_day} 10AM | "
        f"Day-of reminder: {meeting_cron} 8AM | Post-meeting clear: {meeting_cron} 10PM | "
        f"Plus: Mon weekly preview, Wed volunteer, daily reminders, Sun digest"
    )
    return scheduler


def add_one_time_announcement(scheduler: BackgroundScheduler, text: str, run_at: datetime):
    """Queue a one-time group post at a specific datetime."""
    job_id = f"oneshot_{run_at.strftime('%Y%m%d%H%M')}"
    scheduler.add_job(
        _post, args=[text],
        trigger="date", run_date=run_at,
        id=job_id, replace_existing=True,
    )
    logger.info(f"One-time post scheduled for {run_at}: {text[:60]}")
    return job_id
