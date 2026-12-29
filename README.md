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
  certificate.py        # Official ENSET Mohammedia ReportLab PDF renderer
  extra.py              # Additional unwired curriculum modules
  web/
    design.py           # Shared HTML5 layout, icons, module/certificate view-models
    home.py             # Public home route (`/`) and shared Jinja context
    learning.py         # Lessons, explanations, and `/u/<uid>/lesson`, `/u/<uid>/review`
    routes.py           # Guard/CSRF/RBAC, auth, dashboard, quiz, downloads, admin, SMTP, error pages
tests/
  conftest.py           # Autouse isolation fixture (forces temp JSON DB & clears SMTP env)
  test_admin.py
  test_auth.py
  test_database.py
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
- **SMTP / Gmail**: create an App Password after enabling 2-Step Verification at <https://myaccount.google.com/apppasswords>, then fill `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM` in `.env` (or configure Gmail in **Administration > Configuration SMTP**). Without SMTP credentials, certificate emails are saved to `outbox/`.

## Running the App

```powershell
python app.py
```

Open `http://127.0.0.1:5000`. On first run, `core.init_app_data()` creates the PostgreSQL schema (`users`, `attempts`, `module_certificates`, `module_locks`) and ensures an initial admin account exists (`ADMIN_EMAIL` / `admin@example.com`, password printed once unless `ADMIN_PASSWORD` is set). No demo learner accounts are seeded.

## Tests

All tests live in `tests/` and run completely isolated on a temporary JSON database (never touching Supabase or sending real emails):

```powershell
python -m pytest -v
```

## Security Notes

- Keep `.env`, `secret.key`, `mail.key`, `smtp.json`, `data.json`, and `outbox/` out of Git.
- If secrets or runtime files were previously committed in Git history, untrack them with `git rm --cached` and rotate `SECRET_KEY`, database password, and Gmail App Password.
- Login attempt rate limiting is enabled (5 failed attempts per account/IP, 10 per email, 20 per IP within 15 minutes).
- Before public deployment: enable HTTPS (`COOKIE_SECURE=1`), use a shared rate-limit store if running multiple workers, and serve behind a production WSGI server.
