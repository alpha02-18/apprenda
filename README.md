# Apprenda — ENSET Mohammedia (Plateforme Python)

Interactive Python training platform built with Flask, Supabase PostgreSQL (`psycopg`), SymPy, and ReportLab PDF certificates. The web interface is in French with light and pure-black dark modes.

## Project Architecture

```text
app.py                  # Root entrypoint (creates app, initializes DB/accounts, runs Flask)
.env                    # Local secrets: DB, SMTP, SECRET_KEY (gitignored)
.env.example            # Safe configuration template
pytest.ini              # Pytest configuration (testpaths = tests)
requirements.txt        # Python dependencies
static/
  style.css             # ENSET design system (light & neutral-black dark modes)
  app.js                # Theme switch, live search, certificate preview, modals, quiz counter
apprenda/
  __init__.py           # Flask app factory (`create_app`)
  config.py             # Loads `.env` safely via `python-dotenv`
  database.py           # Supabase PostgreSQL (`psycopg`) + local JSON fallback
  core.py               # Curriculum, auth, quiz engine, scoring, certificates, CSV, SMTP/outbox
  messaging.py          # Recipients, attachments, limits, background emails
  message_store.py      # Conversations and files (PostgreSQL or JSON)
  certificate.py        # Official ENSET Mohammedia ReportLab PDF renderer
  extra.py              # Additional unwired curriculum modules
  web/
    design.py           # Shared HTML5 layout, icons, module/certificate view-models
    home.py             # Public home route (`/`) and shared Jinja context
    messages.py         # `/messages` pages for learners and admins
    learning.py         # Lessons, explanations, and `/u/<uid>/lesson`, `/u/<uid>/review`
    routes.py           # Account page, Guard/CSRF/RBAC, auth, dashboard, quiz, downloads, admin, SMTP, error pages
tests/
  conftest.py           # Autouse isolation fixture (forces temp JSON DB & clears SMTP env)
  test_admin.py
  test_auth.py
  test_database.py
  test_messages.py
  test_quality.py
  test_regressions.py
  test_scenario.py
```

## Installation

Requires Python 3.9 or newer:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Configuration (`.env`)

Copy `.env.example` to `.env` and fill in your values (never commit `.env`):

- **Security**: `SECRET_KEY`, `COOKIE_SECURE` (`1` in HTTPS production), `FLASK_DEBUG` (`0`).
- **PostgreSQL / Supabase**: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE=require` (and optional `DATABASE_URL`). Connection kwargs pass the password directly so special characters like `@` are handled safely.
- **SMTP / Gmail**: create an App Password after enabling 2-Step Verification at <https://myaccount.google.com/apppasswords>, then fill `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM` in `.env`. The app never asks for these in the interface. Without them, certificate emails are saved to `outbox/` and messages stay available in the in-app Messagerie only.
- **Links in emails**: set `APP_URL` to the public address of the site to add a "Répondre" button to emails (optional).

- **Server**: `HOST` and `PORT` choose the address. Set `TRUST_PROXY=1` only behind a reverse proxy, so login limits use the visitor's real IP.

## Messagerie

- Admins write to one learner, several learners, a group (progress or module) or everyone. Each learner gets a private conversation, plus an email copy when the option is checked.
- Learners write to the administration and reply from **Messagerie**. All admins share the same inbox.
- Attachments: 5 files per message, 5 MB each, 10 MB in total. File types are checked by extension and content.
- Limits: learners 10 messages per 10 minutes and 20 files per hour, admins 30 sends per 10 minutes and 100 files per hour, 450 emails per day. They are set at the top of `apprenda/messaging.py`.
- Emails are sent in the background. Failed ones can be sent again from **Envoyés** or from the conversation.

## Running the App

```powershell
python app.py
```

The app runs on Waitress, a production server that works on Windows and Linux. With `FLASK_DEBUG=1` it uses the Flask development server instead.

Open `http://127.0.0.1:5000`. On first run, `core.init_app_data()` creates the PostgreSQL schema (`users`, `attempts`, `module_certificates`, `module_locks`, `message_threads`, `messages`, `message_batches`, `message_files`) and ensures an initial admin account exists (`ADMIN_EMAIL` / `admin@example.com`, password printed once unless `ADMIN_PASSWORD` is set). No demo learner accounts are seeded.

## Tests

All tests live in `tests/` and run completely isolated on a temporary JSON database (never touching Supabase or sending real emails):

```powershell
python -m pytest -v
```

## Security Notes

- Keep `.env`, `secret.key`, `data.json`, `messages.json`, `uploads/`, and `outbox/` out of Git.
- If secrets or runtime files were previously committed in Git history, untrack them with `git rm --cached` and rotate `SECRET_KEY`, database password, and Gmail App Password.
- Login attempt rate limiting is enabled (5 failed attempts per account/IP, 10 per email, 20 per IP within 15 minutes).
- Changing or resetting a password signs out every other session of that account.
- Pages are sent with a Content Security Policy. Scripts must stay in `static/`, inline scripts are blocked.
- Calculations in the SymPy lab run in a separate process with an 8 second limit.
- Before public deployment: enable HTTPS and set `COOKIE_SECURE=1`. Keep a single server process: login limits and email codes are held in memory.
