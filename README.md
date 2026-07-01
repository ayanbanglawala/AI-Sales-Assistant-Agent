# Nxvora — AI Sales Assistant (Control Panel)

A production-style Django + Tailwind front end for your existing AI Sales
Assistant agent. **Your agent's logic was not changed** — it lives untouched
inside `agent_core/` and the web app simply calls it and shows you what it's
doing.

---

## 1. Project structure

```
NxvoraAISalesAssistant/
├── agent_core/                 ← YOUR original agent, basically untouched
│   ├── main.py                 (terminal app — still works exactly as before)
│   ├── config.py                (small edit: paths are now absolute, see below)
│   ├── services/                 sales_agent, inbox_monitor, email_service…
│   ├── tools/
│   │   ├── outlook/              auth.py (added 3 web-login methods, no secret)
│   │   ├── email/, calendar/, rag/, memory/
│   ├── knowledge_base/company/   your PDFs
│   ├── vector_store/             FAISS index
│   └── storage/ms_token_cache.bin  ← Outlook login token cache (stays logged in)
│
├── webui/                       Django project settings/urls
├── core/                        Shared models + the ONLY bridge to agent_core
│   ├── models.py                 Conversation, Message, ProcessedEmail,
│   │                              CalendarEventCache, ActivityLog, KnowledgeDocument,
│   │                              AgentRunState
│   ├── agent_bridge.py           every call into agent_core goes through here
│   └── agent_runner.py           the background thread ("Run Agent" button)
│
├── accounts/                    Microsoft sign-in (login/callback/logout)
├── dashboard/                   KPIs, agent on/off, upcoming meetings, activity feed
├── inbox/                       processed emails, live unread preview, compose
├── calendarapp/                 live-updating calendar + manual scheduling
├── knowledge/                   PDF upload + rebuild index + ask-the-KB
├── activity/                    full agent log / audit trail
├── customers/                   "All Customers" — one thread per customer
│
├── templates/                   all HTML (Tailwind via CDN, dark/light theme)
├── static/css/nxvora.css        design tokens (color, type, the signature
│                                 "pulse" element representing the live agent)
├── static/js/app.js             theme toggle, meeting-reminder notifications,
│                                 calendar live polling
│
├── db.sqlite3                   ALL web-UI data (conversations, logs, cache…)
├── .env                         the 4 lines you gave me — unchanged format
└── requirements.txt
```

---

## 2. Install & run

```bash
cd NxvoraAISalesAssistant
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

pip install -r requirements.txt

python manage.py migrate
python manage.py runserver
```

Open **http://127.0.0.1:8000** → you'll land on the Microsoft sign-in screen.

---

## 3. Fixing the `AADSTS70002 ... client_secret` error (important)

That error happened because the previous attempt registered the redirect URI
under the **"Web"** platform in Azure AD. Azure treats anything under "Web"
as a *confidential client* and demands a client secret — which is exactly
what you told me you don't want in `.env`.

The fix: register the redirect URI under **"Mobile and desktop
applications"** instead. That tells Azure this is a *public client*, so the
same `PublicClientApplication` your terminal app already uses can do the
browser login with PKCE and **zero secret**, then cache the token to
`agent_core/storage/ms_token_cache.bin` — exactly like before, so you only
log in once until you click "Sign out".

**Steps in the Azure Portal:**

1. Go to **Azure Active Directory → App registrations** → your app
   (Client ID `bac54743-...`).
2. Open **Authentication**.
3. If you see a "Web" platform with a secret requirement, you can leave it
   or delete it — it isn't used.
4. Click **"Add a platform" → "Mobile and desktop applications"**.
5. Under **Custom redirect URIs**, add exactly:
   ```
   http://127.0.0.1:8000/accounts/microsoft/callback/
   ```
   (If you ever run the server on a different host/port, add that exact
   callback URL too — Django builds it automatically from the host you
   browse to, so just make sure whatever URL is in your browser's address
   bar matches an entry here.)
6. Scroll down — you do **not** need to enable "Allow public client flows"
   for this platform type, it's implied. Leave "ID tokens"/"Access tokens"
   unchecked (not needed for this flow).
7. Click **Save**.
8. Under **API permissions**, confirm these delegated Microsoft Graph
   permissions are present (they should already be, since they're requested
   in `config.py`): `User.Read`, `Mail.Read`, `Mail.Send`, `Mail.ReadWrite`,
   `Calendars.Read`, `Calendars.ReadWrite`.
9. **Do not** add anything to `MS_CLIENT_SECRET` in `.env` — leave it blank,
   exactly as you specified. The app never reads it.

If you ever see the error again, it almost always means the redirect URI is
still sitting under "Web" instead of "Mobile and desktop applications" —
remove it from "Web" and re-add it under the correct platform.

---

## 4. How "stay logged in" works

* First sign-in opens the real Microsoft login page in your browser
  (`/accounts/microsoft/start/` → Microsoft → `/accounts/microsoft/callback/`).
* On success, MSAL writes an encrypted-on-disk token cache to
  `agent_core/storage/ms_token_cache.bin` and Django sets
  `request.session["ms_signed_in"] = True`.
* Every subsequent page load, `core/agent_bridge.get_access_token()` (inside
  `agent_core/tools/outlook/auth.py`) silently refreshes the token from that
  cache — no browser popup, no re-login.
* You stay signed in **until you click "Sign out"** in the top-right menu,
  which deletes the token cache file and clears the Django session — matching
  exactly what you asked for.

---

## 5. The background agent ("Run Agent" button)

* Click **Run Agent** in the sidebar → starts a background Python thread
  (`core/agent_runner.py`) that calls the exact same pipeline your terminal
  app's `InboxMonitor` used: fetch unread mail → classify → schedule meeting
  / answer from knowledge base / send a general reply → mark as read.
* It keeps running **across pages** — navigate anywhere in the app, the
  agent keeps working in the background, exactly like you wanted "to look
  realistic."
* **The check interval is controlled only in code**, per your request — open
  `webui/settings.py` and change:
  ```python
  AGENT_CHECK_INTERVAL_SECONDS = 60   # change to 30, 600, 1800, etc.
  ```
  There is intentionally no UI control for this.
* Click **Stop Agent** to stop it. It also auto-stops if you sign out.

> Note: Django's `runserver` autoreloader runs your app in a single worker
> process, so the background thread lives for as long as that process runs.
> For a real production deployment, run with `gunicorn`/`waitress` using a
> single worker (or move the loop to Celery/APScheduler) — see §8.

---

## 6. New functionality I added (wasn't in the original zip)

Per your request, a few pieces didn't exist yet, so I built them on top of
your agent without touching its core logic:

* **Inbox summarisation in the UI** — every processed email is stored with
  its full AI summary, category, priority and an "Answered / Pending" tag
  (`core/models.ProcessedEmail`, populated in `agent_bridge.process_one_cycle`).
* **Conversation history per customer ("All Customers")** — `Conversation` +
  `Message` models group every inbound email and every automatic reply by
  customer address, so you can open one customer and see the whole thread.
* **Agent Activity log** — a structured audit trail (`ActivityLog`) instead
  of only terminal `print()` statements.
* **Calendar live refresh** — `calendarapp` polls a small JSON endpoint every
  20s and re-renders the list without a full page reload.
* **Meeting reminder notifications** — `dashboard/api_notifications` finds
  events starting within `MEETING_REMINDER_MINUTES` (default 15, also set in
  `settings.py`) and the browser shows a toast + plays a short chime the
  first time it sees each one.
* **Knowledge base upload UI** — uploads save into
  `agent_core/knowledge_base/company/` (the exact folder your `KnowledgeLoader`
  already reads from) and "Rebuild Knowledge Base" re-runs your existing
  loader → splitter → FAISS pipeline.
* **Automatic Microsoft Teams link on every scheduled meeting** — every event
  the agent creates (or you create manually) now sets `isOnlineMeeting` on
  the Graph event, so Outlook generates a real Teams join link. Because the
  email sender is always added as an attendee, Microsoft sends *them* the
  calendar invite — with that Teams link in it — and the event lands on
  their own Outlook calendar automatically, no extra step needed. The
  confirmation email the agent sends also has the join link appended to the
  body. The link shows up as "🔗 Join meeting" on the Dashboard and
  Calendar pages too, and the Calendar page shows a green **Join** button
  10 minutes before each meeting starts (through to when it ends).

* **Free fallback video link for personal Microsoft accounts** — real Teams
  meetings only work if the connected Outlook account is a *licensed
  work/school Microsoft 365 account*. Personal accounts (`@outlook.com`,
  `@hotmail.com`, `@live.com`) silently can't have a Teams meeting attached
  via the API — Microsoft just creates a plain event with no link, no error.
  `agent_core/tools/calendar/google_meet.py` detects this (no `joinUrl`
  came back from Graph) and instead generates a real **Google Meet** link —
  works with any free personal Gmail account. It's embedded into the event
  body (so it's visible right inside Outlook too, and set as the event's
  Location for extra visibility) and re-extracted automatically whenever the
  calendar is synced again. **One-time setup required** — see §10 below.
  Note: Outlook only shows its native blue "Join" button for Teams/Skype
  meetings; for Google Meet the link is a regular clickable hyperlink in
  the event body/location instead — there's no way to fake Microsoft's
  native button for a non-Microsoft provider. The Dashboard and Calendar
  pages in this app, however, render a real **Join** button for either link
  type, appearing 10 minutes before start through to the meeting's end.

---

## 7. Small, intentional edits inside `agent_core/`

I kept changes to the absolute minimum needed to make a *file-based, single
working directory* terminal tool behave correctly when imported by a web
server whose working directory is different:

| File | Change | Why |
|---|---|---|
| `config.py` | Paths (`TOKEN_CACHE_FILE`, `LOG_FILE`) are now absolute, anchored to `agent_core/` | Previously relative to `cwd`, which broke once Django (running from the project root) imported the module |
| `tools/outlook/auth.py` | Added `get_auth_code_flow`, `complete_auth_code_flow`, `is_logged_in`, `current_account`; `get_access_token` now refreshes silently every call | Needed a *web* login (no popup browser window) using the same secret-free `PublicClientApplication`; nothing about `main.py`'s terminal flow changed |
| `tools/rag/vector_store.py`, `tools/rag/loader.py` | Default paths now resolve relative to `agent_core/` instead of `cwd` | Same cwd issue as above — `main.py` still behaves identically since its cwd already was `agent_core/` |

Nothing else changed. `main.py` still runs standalone exactly as before —
`python agent_core/main.py`.

---

## 8. Going to production

This is wired for local/dev use (SQLite, Django dev server, Tailwind CDN) so
you can demo it immediately. Before a real client deployment:

* Set `DJANGO_DEBUG=False` and a strong `DJANGO_SECRET_KEY` in `.env`.
* Run behind `gunicorn`/`waitress` + nginx, with `python manage.py collectstatic`.
* Add your real domain to `ALLOWED_HOSTS` in `webui/settings.py` and add the
  matching redirect URI in Azure AD ("Mobile and desktop applications").
* Compile Tailwind instead of the CDN build for smaller/faster page loads.
* Move the background loop to a proper task runner (Celery beat / APScheduler
  / systemd timer) so it survives worker restarts and scales past one process.

---

## 9. .env (exactly as you specified)

```
MISTRAL_API_KEY="..."

AZURE_CLIENT_ID="..."
MS_CLIENT_SECRET=
AZURE_TENANT_ID="common"
```

Nothing else is required. `DJANGO_SECRET_KEY` / `DJANGO_DEBUG` are optional —
sane defaults are used if you don't add them.

---

## 10. One-time Google Meet setup (free)

Real Teams meetings only work on licensed Microsoft 365 work/school
accounts. To get a real, joinable video link on personal Outlook accounts
too, the agent uses Google Meet instead — but Google still requires the
link to be minted through a real Google Calendar event (you can't fabricate
a meet.google.com code the way you could with a generic room name). This is
a **one-time** setup, using any free Gmail account:

1. Go to **[console.cloud.google.com](https://console.cloud.google.com/)** →
   create a project (any name).
2. **APIs & Services → Library** → search **"Google Calendar API"** → Enable.
3. **APIs & Services → OAuth consent screen** → choose **External** → fill in
   an app name/email → you can leave it in "Testing" mode and just add your
   own Gmail address under **Test users**.
4. **APIs & Services → Credentials → Create Credentials → OAuth client ID**
   → Application type: **Desktop app** → Create → **Download JSON**.
5. Save that downloaded file as exactly:
   ```
   agent_core/credentials/credentials.json
   ```
6. From a terminal, run **once**:
   ```bash
   cd agent_core
   python setup_google_meet.py
   ```
   This opens your browser — sign in with any Gmail account and approve
   calendar access. It saves a token to
   `agent_core/storage/google_token.json`. You never have to run this again
   unless you delete that file or revoke access.

After this, every meeting the agent books on a personal Outlook account
automatically gets a real Google Meet link — no further setup, no API key
in `.env`, nothing in the UI.

If you skip this setup, meetings still get created and the sender still
gets the calendar invite — there just won't be a video link attached, and
the Activity Log will show a warning explaining exactly what to do.

---

## 11. All AI prompts live in one file

Every prompt sent to the AI (email classification, meeting-detail
extraction, all 4 reply-writing styles, and the knowledge-base Q&A prompt)
lives in a single file:

```
agent_core/prompts.py
```

Each one is a clearly-named, clearly-commented constant — to change how the
agent classifies emails, writes a meeting confirmation, or answers
knowledge-base questions, edit the matching constant in that one file. You
never need to hunt through `classifier.py`, `extractor.py`,
`reply_generator.py`, or `answer_generator.py` — they just import from here.

---

## 12. Switching Outlook accounts (data isolation)

This agent represents **one** connected Outlook mailbox at a time. Two
things make sure switching accounts is clean:

* **Auth fix** — `agent_core/tools/outlook/auth.py`'s `logout()` had a bug
  where it replaced the in-memory token cache object instead of clearing
  the one MSAL's `PublicClientApplication` actually held a reference to —
  meaning the *old* account's token could still silently be reused for
  Graph calls after "logging out". Fixed: `logout()` now explicitly removes
  every account from the cache MSAL is actually using
  (`self.app.remove_account(...)`), so a fresh sign-in starts completely
  clean at the Microsoft Graph level.
* **Workspace data isolation** — `core/agent_bridge.ensure_workspace_matches_account()`
  runs on every successful sign-in. If the account that just signed in is
  **different** from whichever account the current Inbox/Customers/Calendar/
  Activity Log data belongs to, all of that mailbox-scoped data is wiped
  automatically before the new account's data starts populating — so you
  never see one account's emails or customers while signed in as another.
  Signing back in with the **same** account keeps its history intact. Your
  uploaded knowledge-base PDFs are untouched either way — those are company
  assets, not tied to a particular mailbox.
