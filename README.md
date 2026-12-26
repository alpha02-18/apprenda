# Apprendo

An interactive training platform built with Python and Flask, with progress tracking and PDF certificates. The interface is in French.

## Features
- 3 modules (Python basics, data analysis, symbolic calculation) and a bank of 30 questions
- Short lessons, quiz corrections with explanations, and skill progress bars
- 5-question quizzes drawn without repetition from a reproducible seed
- Weighted scores, feedback per skill, 70 % pass mark, 3 attempts per module
- Module prerequisites and save/resume
- Learner and administrator accounts
- Certificates per module (sent by the admin) and a final certificate (automatic)
- CSV report per learner

## Installation
Requires Python 3.9 or newer. Run these commands inside the project folder.

Windows (PowerShell):

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install flask sympy reportlab cryptography pytest

macOS / Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install flask sympy reportlab cryptography pytest

## Usage

    python app.py

Open http://127.0.0.1:5000. Press Ctrl+C to stop.

| Account | Login |
|---|---|
| Administrator | `admin@example.com`; the password is printed in the terminal when the account is created |
| Demo learner | `amine@example.com` / `demo1234` |

To choose the admin password, set `ADMIN_PASSWORD` before the first start.

## Administrator guide
- Lock or open each module's quiz
- Generate and send certificates to everyone who passed a module
- Create accounts, give back attempts, delete learners, export reports

## Gmail setup
1. Turn on 2-Step Verification in your Google account.
2. Create an app password at https://myaccount.google.com/apppasswords
3. In the app, open **Administration > Connexion Gmail** and enter the address and app password.
4. Click **Envoyer les e-mails en attente** to send queued messages.

Without Gmail, messages are stored in `outbox/`.

## Tests

    python -m pytest

## Project structure
| File | Role |
|---|---|
| `app.py` | Web routes and pages |
| `core.py` | Questions, quizzes, accounts, certificates, e-mail |
| `learning.py` | Lessons and corrections |
| `home.py` | Public home page (add your logo as `static/logo.png`) |
| `design.py` | Shared layout, light and dark themes |
| `test_*.py` | Tests for the scenarios, access rights and admin actions |

## Private files
Created while the app runs: `data.json`, `secret.key`, `mail.key`, `smtp.json`, `outbox/`. Do not share or publish them. Deleting `data.json` erases all accounts and results.

## Limitations
Built for local use. Before going online: remove demo accounts, add HTTPS, limit login attempts, use a production server and a real database.
