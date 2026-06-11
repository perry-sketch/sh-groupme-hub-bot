# GroupMe Bot — Angelo Perry / Steadfast Haven · Byrd9 Studio · SEY Media

A self-hosted GroupMe bot for managing 50+ team members across three organizations.
Commands, polls, tasks, events, and auto-responses — all in one group chat.

---

## Table of Contents

1. [Features](#features)
2. [Quick-start (local)](#quick-start-local)
3. [Step 1 — Register your bot on GroupMe](#step-1--register-your-bot-on-groupme)
4. [Step 2 — Get your IDs](#step-2--get-your-ids)
5. [Step 3 — Deploy to Render.com (free)](#step-3--deploy-to-rendercom-free)
6. [Step 4 — Set your webhook URL in GroupMe](#step-4--set-your-webhook-url-in-groupme)
7. [Command Reference](#command-reference)
8. [Auto-responses](#auto-responses)
9. [Scheduled Jobs](#scheduled-jobs)
10. [Data Files](#data-files)
11. [Customization](#customization)

---

## Features

| Feature | How |
|---|---|
| Announcements | `!announce [message]` |
| Member roles | `!role @name [role]` |
| Task assignment | `!assign @name [task]` / `!tasks` / `!done [#]` |
| Polls | `!poll create ...` / `!vote [A-E]` / `!results` |
| Auto-responses | Keyword triggers — no `!` needed |
| Event calendar | `!event MM/DD title` / `!schedule` |
| Roster | `!roster` |
| Role broadcast | `!broadcast [role] [message]` |
| Scheduled posts | Weekly schedule preview + daily event reminders |
| Health check | `GET /health` |

---

## Quick-start (local)

```bash
# 1. Clone or download this folder
cd groupme_bot

# 2. Create a virtual environment
python3 -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set environment variables (see config.py)
export BOT_ID="your_bot_id"
export ACCESS_TOKEN="your_access_token"
export ADMIN_USER_ID="your_groupme_user_id"
export GROUP_ID="your_group_id"

# 5. Run
python app.py
```

To expose your local server for testing, use [ngrok](https://ngrok.com/):
```bash
ngrok http 5000
# Copy the https://xxxx.ngrok.io URL → use it as your webhook (Step 4)
```

---

## Step 1 — Register your bot on GroupMe

1. Go to **[dev.groupme.com](https://dev.groupme.com)** and log in with your GroupMe account.
2. Click **"Bots"** in the top nav → **"Create Bot"**.
3. Fill in:
   - **Name** — e.g. `SH Hub Bot`
   - **Group** — select the GroupMe group you manage
   - **Avatar URL** *(optional)* — a logo or headshot URL
   - **Callback URL** — leave blank for now (you'll fill this in Step 4)
4. Click **"Submit"**.
5. Copy your **Bot ID** — you'll need it in Step 2.

---

## Step 2 — Get your IDs

### Bot ID
You just copied this from dev.groupme.com/bots.

### Group ID
On the same Bots page, your bot's group is shown with its ID next to it. Or:
- Open GroupMe on the web → click your group → the URL will be:
  `https://app.groupme.com/groups/XXXXXXX` — that number is your **Group ID**.

### Access Token
- On [dev.groupme.com](https://dev.groupme.com), click your name (top-right) → **"Access Token"**.
- Copy the token — it looks like a long alphanumeric string.

### Your User ID (ADMIN_USER_ID)
This is the trickiest one. Two options:

**Option A — Webhook method (recommended):**
1. Temporarily set your Callback URL to an [ngrok](https://ngrok.com/) URL (see Quick-start).
2. Send any message to the group.
3. In your terminal, look at the printed JSON payload — your `sender_id` is your User ID.

**Option B — GroupMe API:**
```bash
curl "https://api.groupme.com/v3/users/me?token=YOUR_ACCESS_TOKEN"
# Look for "id" in the response
```

---

## Step 3 — Deploy to Render.com (free)

Render's free tier keeps your bot live 24/7 at no cost.

### 3a. Push to GitHub
```bash
git init
git add .
git commit -m "Initial GroupMe bot"
# Create a new repo on github.com, then:
git remote add origin https://github.com/YOUR_USERNAME/groupme-bot.git
git push -u origin main
```

### 3b. Create a Render service
1. Go to **[render.com](https://render.com)** → sign up/log in.
2. Click **"New +"** → **"Web Service"**.
3. Connect your GitHub account → select the `groupme-bot` repo.
4. Render will detect `render.yaml` automatically. Confirm settings:
   - **Name**: `groupme-bot` (or whatever you like)
   - **Branch**: `main`
   - **Runtime**: Python
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --workers 1 --timeout 30 --bind 0.0.0.0:$PORT`
5. Click **"Create Web Service"**.

### 3c. Set environment variables in Render
In the Render dashboard → your service → **"Environment"** tab, add:

| Key | Value |
|---|---|
| `BOT_ID` | Your Bot ID from GroupMe |
| `GROUP_ID` | Your Group ID |
| `ACCESS_TOKEN` | Your GroupMe Access Token |
| `ADMIN_USER_ID` | Your GroupMe User ID |
| `ADMIN_NAME` | `Angelo Perry` |
| `ADMIN_CONTACT` | `angeloperryjr@gmail.com` |

> **Never commit real credentials to GitHub.** Render's env vars stay private.

### 3d. Get your Render URL
After deployment, Render gives you a URL like:
`https://groupme-bot-xxxx.onrender.com`

Copy it — you need it in Step 4.

---

## Step 4 — Set your webhook URL in GroupMe

1. Go back to **[dev.groupme.com/bots](https://dev.groupme.com/bots)**.
2. Click **"Edit"** next to your bot.
3. Set the **Callback URL** to:
   ```
   https://groupme-bot-xxxx.onrender.com/webhook
   ```
4. Click **"Update Bot"**.

Your bot is now live. Send `!help` in the group to confirm it responds.

---

## Command Reference

### Anyone in the group

| Command | What it does |
|---|---|
| `!help` | Show all available commands |
| `!roster` | List all members and their roles |
| `!tasks` | Show YOUR open tasks |
| `!done [#]` | Mark task number # complete |
| `!schedule` | Show next 3 upcoming events |
| `!poll` | Show the current active poll |
| `!vote [A/B/C...]` | Vote in the active poll |
| `!results` | Show poll vote totals |

### Admin only (your GroupMe account)

| Command | What it does |
|---|---|
| `!announce [message]` | Post a formatted announcement to the group |
| `!role @name [role]` | Set a member's role (volunteer, staff, crew, etc.) |
| `!assign @name [task]` | Assign a task to a member |
| `!event [MM/DD] [title]` | Add an event/deadline to the calendar |
| `!event [MM/DD] [title] \| [description]` | Add event with description |
| `!poll create [question] \| [A] \| [B] \| [C]` | Start a poll (max 5 options) |
| `!closepoll` | Close the active poll and show final results |
| `!cleartasks` | Remove all completed tasks |
| `!broadcast [role] [message]` | Post a group message targeting a role |
| `!removeevent [id]` | Remove an event (ID shown when event was added) |

### Valid roles
`volunteer` · `staff` · `crew` · `admin` · `board` · `intern` · `contractor` · `partner` · `member`

---

## Auto-responses

These trigger without a `!` command — the bot watches for keywords:

| Trigger words | Bot reply |
|---|---|
| "schedule", "when is", "when's", "what's coming up" | Next 3 events from the calendar |
| "who's in charge", "contact info", "who do I contact" | Admin contact card |
| "help me", "I need help" | Full command list |

---

## Scheduled Jobs

The bot runs two automatic jobs:

| Job | When | What |
|---|---|---|
| Weekly Schedule Preview | Every Monday, 9:00 AM ET | Posts next 3 upcoming events to the group |
| Daily Event Reminder | Every day, 8:00 AM ET | Posts a heads-up if there's an event today |

> **Note:** On Render's free tier, the service spins down after 15 minutes of inactivity. Scheduled jobs may be delayed or miss their window. To keep the bot reliably "always on," use [UptimeRobot](https://uptimerobot.com/) (free) to ping your `/health` endpoint every 5 minutes. See below.

### Keeping the bot alive with UptimeRobot (free)
1. Go to [uptimerobot.com](https://uptimerobot.com) → create a free account.
2. Click **"Add New Monitor"**:
   - Type: **HTTP(s)**
   - Friendly Name: `GroupMe Bot`
   - URL: `https://groupme-bot-xxxx.onrender.com/health`
   - Monitoring Interval: **5 minutes**
3. Save. UptimeRobot now pings your bot every 5 minutes, keeping Render awake.

---

## Data Files

All data is stored as JSON in the `data/` folder. The files are human-readable and easy to edit directly if needed.

| File | Contents |
|---|---|
| `data/members.json` | All registered members with user_id, name, role, joined_date |
| `data/tasks.json` | All tasks with assignment, status, and timestamps |
| `data/events.json` | All calendar events |
| `data/polls.json` | Current poll question, options, and votes |

> **Render note:** Render's free tier uses an ephemeral filesystem — data files reset on each deploy. For persistence across deploys, consider [Render Disks](https://render.com/docs/disks) ($1/month) or swap `data_manager.py` to use a free [Supabase](https://supabase.com) PostgreSQL database.

---

## Customization

### Add a new keyword auto-response
In `commands.py`, add a tuple to `_AUTO_RULES`:
```python
(["your trigger phrase", "alternate phrase"],
 lambda sid, sname, text: "Your bot reply here"),
```

### Add a new command
1. Write a handler function in `commands.py` (return a string).
2. Add it to `command_map` (or `admin_map`) in `_route_command()`.

### Add a new scheduled job
In `scheduler.py`, inside `build_scheduler()`:
```python
scheduler.add_job(
    your_function,
    trigger=CronTrigger(day_of_week="fri", hour=17, minute=0),
    id="friday_reminder",
)
```

### Change the bot's timezone
In `scheduler.py`, edit the `BackgroundScheduler` line:
```python
scheduler = BackgroundScheduler(timezone="America/Chicago")
```
Full list: [List of tz database time zones](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones)

---

## Troubleshooting

**Bot doesn't respond**
- Confirm the Callback URL is set correctly in dev.groupme.com
- Check Render logs (Dashboard → your service → "Logs")
- Make sure `BOT_ID` and `ADMIN_USER_ID` env vars are set correctly

**Commands work but bot doesn't reply**
- The bot ignores its own messages. Confirm your GroupMe account is NOT the bot account.
- Check `BOT_ID` — it should match exactly what GroupMe shows.

**"Admin only" commands don't work**
- Confirm `ADMIN_USER_ID` matches your actual GroupMe `sender_id`
- Send any message to the group and check Render logs for the printed `sender_id`

**Scheduled jobs not firing**
- Render free tier spins down without traffic. Use UptimeRobot to keep it alive.
- Check the Render logs for APScheduler job execution messages.

---

*Built for Angelo Perry — Steadfast Haven · Byrd9 Studio · SEY Media*
