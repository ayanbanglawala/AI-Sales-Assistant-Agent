# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with the Nxvora AI Sales Assistant repository.

## Project Overview

Nxvora is a Django + Tailwind dashboard that wraps an existing AI Sales Assistant agent (`agent_core/`) without modifying its core logic. The Django apps provide:

- Microsoft OAuth login (public client, no client secret)
- Dashboard with KPIs, agent toggle, upcoming meetings, activity feed
- Inbox UI with AI summaries, categorization, and reply generation
- Calendar with live updates and meeting scheduling
- Knowledge base upload & querying (FAISS + sentence‑transformers)
- Activity log / audit trail
- Customer‑centric conversation threading
- Background agent thread that processes inbound mail continuously

The original agent logic lives entirely in `agent_core/` and can still be run standalone via `python agent_core/main.py`.

## Development Setup

### Prerequisites
- Python 3.11+ (tested with 3.11)
- Git
- (Optional) virtualenv or venv

### Steps
1. **Clone the repository** (if not already done)
   ```bash
   git clone <repo-url>
   cd NxvoraAISalesAssistant
   ```

2. **Create a virtual environment** (optional but recommended)
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment variables**
   Copy the example `.env` (already present) and fill in the required keys:
   ```
   MISTRAL_API_KEY="your-mistral-key"
   AZURE_CLIENT_ID="your-azure-client-id"
   MS_CLIENT_SECRET=          # leave empty for public‑client flow
   AZURE_TENANT_ID="common"   # or your tenant id
   # Optional Django overrides
   DJANGO_SECRET_KEY="your‑secret‑key"
   DJANGO_DEBUG="False"
   ```

5. **Apply database migrations**
   ```bash
   python manage.py migrate
   ```

6. **Create a superuser (optional, for admin access)**
   ```bash
   python manage.py createsuperuser
   ```

7. **Start the development server**
   ```bash
   python manage.py runserver
   ```
   Open <http://127.0.0.1:8000> in your browser. You will be redirected to the Microsoft sign‑in page.

### Azure AD Setup (important)

The app uses MSAL as a public client; **no client secret** is required. In Azure Portal:

1. Navigate to **Azure Active Directory → App registrations → your app**.
2. Under **Authentication**, ensure a redirect URI of the form `http://127.0.0.1:8000/accounts/microsoft/callback/` exists under **Mobile and desktop applications** (not under “Web”).
3. Under **API permissions**, confirm the delegated Microsoft Graph permissions (`User.Read`, `Mail.Read`, `Mail.Send`, `Mail.ReadWrite`, `Calendars.Read`, `Calendars.ReadWrite`) are granted.
4. Do **not** set a value for `MS_CLIENT_SECRET` in `.env`.

(See the full README for detailed steps.)

### Optional: Google Meet fallback (personal Outlook accounts)

If you want the agent to generate real Google Meet links for personal Outlook accounts, follow the one‑time setup in the README under **§10. One‑time Google Meet setup**.

## Common Django Commands

| Command | Purpose |
|---------|---------|
| `python manage.py runserver` | Start development server |
| `python manage.py makemigrations` | Create new migrations after model changes |
| `python manage.py migrate` | Apply migrations |
| `python manage.py createsuperuser` | Create admin user |
| `python manage.py collectstatic` | Collect static files for production |
| `python manage.py test` | Run all tests |
| `python manage.py test <app_label>` | Run tests for a specific app (e.g., `python manage.py test accounts`) |
| `python manage.py shell` | Open Django shell |
| `python manage.py clearsessions` | Clear expired sessions |

## Running the Standalone Agent

The original agent in `agent_core/` works unchanged. To test it outside Django:

```bash
cd agent_core
python main.py
```

This will start the terminal‑based inbox monitor exactly as before.

## Running the Background Agent from Django

The “Run Agent” button in the sidebar starts a background thread (`core/agent_runner.py`) that polls the inbox at the interval defined in `webui/settings.py`:

```python
AGENT_CHECK_INTERVAL_SECONDS = 60  # seconds
```

To adjust the polling interval, edit that setting and restart the server.

## Project Structure (High‑Level)

```
NxvoraAISalesAssistant/
├── agent_core/                 # ← Original AI agent (unchanged core)
│   ├── main.py                 # Terminal entry point
│   ├── config.py               # Paths made absolute for Django integration
│   ├── services/               # sales_agent, inbox_monitor, email_service…
│   ├── tools/                  # Outlook, email, calendar, RAG, memory…
│   ├── knowledge_base/         # Company PDFs
│   ├── vector_store/           # FAISS index
│   └── storage/                # Token cache (ms_token_cache.bin)
├── webui/                      # Django settings, URLs, WSGI
├── core/                       # Shared models + agent bridge
│   ├── models.py               # Conversation, Message, ProcessedEmail, etc.
│   ├── agent_bridge.py         # All calls into agent_core go through here
│   └── agent_runner.py         # Background thread loop
├── accounts/                   # Microsoft OAuth login / callback
├── dashboard/                  # KPIs, agent toggle, upcoming meetings, activity feed
├── inbox/                      # Processed emails, live unread preview, compose
├── calendarapp/                # Live calendar + manual scheduling
├── knowledge/                  # PDF upload + index rebuild + Ask‑the‑KB
├── activity/                   # Full agent log / audit trail
├── customers/                  # Conversation threading per customer
├── templates/                  # HTML (Tailwind via CDN, dark/light theme)
├── static/                     # CSS, JS, images
│   ├── css/nxvora.css          # Design tokens, pulse element
│   └── js/app.js               # Theme toggle, notifications, polling
└── db.sqlite3                  # SQLite dev database
```

### Key Apps

- **core**: Contains Django models shared across apps and the agent bridge that translates Django calls into calls to the original agent.
- **accounts**: Handles Microsoft OAuth flow (login/callback/logout) using MSAL `PublicClientApplication`.
- **dashboard**: Shows overall status, toggles the background agent, shows upcoming meetings and recent activity.
- **inbox**: Lists processed emails, shows AI‑generated summary/category/priority, allows manual reply or sending AI‑drafted replies.
- **calendarapp**: Displays events from Outlook/Google, polls for changes, allows creating meetings (which the agent can also create).
- **knowledge**: UI for uploading PDFs, rebuilding the FAISS index, and querying the knowledge base.
- **activity**: Stores an audit trail of every agent action (email processed, meeting created, etc.).
- **customers**: Groups all emails and agent replies by customer SMTP address for a threaded view.

## Extending / Customizing

- **Agent prompts**: All prompts sent to the LLM (email classification, meeting extraction, reply styles, knowledge‑base Q&A) live in `agent_core/prompts.py`. Edit the constants there to change agent behavior.
- **Agent logic**: Avoid modifying files inside `agent_core/` unless you are fixing a bug or updating the original agent. The bridge (`core/agent_bridge.py`) isolates the Django app from the agent’s internal APIs.
- **Adding new UI features**: Follow the existing app structure—add models in the relevant app’s `models.py`, views in `views.py`, URLs in `urls.py`, and templates in `templates/<app_name>/`.
- **Changing the agent polling interval**: Edit `AGENT_CHECK_INTERVAL_SECONDS` in `webui/settings.py`.
- **Switching databases**: For production, change the `DATABASES` setting in `webui/settings.py` to PostgreSQL or MySQL, run `makemigrations`/`migrate`, and adjust any necessary settings.

## Testing

The repository currently does not include a test suite. To add tests:

1. Create a `tests.py` inside any app (or a `tests/` module).
2. Follow Django’s testing conventions (`django.test.TestCase`).
3. Run tests with `python manage.py test`.

When adding new models or views, consider adding at least one smoke test.

## Code Style & Linting

The project does not enforce a specific formatter or linter in `requirements.txt`. If you wish to enforce a style, you may add tools such as `black`, `ruff`, or `flake8` to your development environment and configure them as desired. They are not required for the application to run.

## Production Considerations

- Set `DJANGO_DEBUG=False` and provide a strong `DJANGO_SECRET_key`.
- Deploy behind a WSGI server (gunicorn, waitress, uwsgi) with a reverse proxy (nginx, Caddy).
- Use a production‑grade database (PostgreSQL/MySQL) instead of SQLite.
- Collect static files: `python manage.py collectstatic`.
- Consider moving the background agent loop to a dedicated task queue (Celery beat, APScheduler, or systemd timer) for reliability across worker restarts.

---

*This CLAUDE.md is intended to help future instances of Claude Code quickly understand how to develop, test, and deploy within this repository.*