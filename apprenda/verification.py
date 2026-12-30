"""Confirmation de l'adresse e-mail par code avant la création du compte."""
import html
import secrets
import time
import uuid
from email.message import EmailMessage

from apprenda import core

TTL = 600          # validité du code (secondes)
MAX_TRIES = 5
COOLDOWN = 60      # délai minimal entre deux envois à la même adresse

# En mémoire : un redémarrage annule les inscriptions non confirmées.
# Suppose un seul processus serveur.
PENDING = {}


SENDS = {}
MAX_SENDS_PER_IP = 20


def check_sender(ip):
    now = time.time()
    for key in [k for k, v in SENDS.items() if now - v[-1] > 3600]:
        SENDS.pop(key, None)
    recent = [t for t in SENDS.get(ip, []) if now - t < 3600]
    if len(recent) >= MAX_SENDS_PER_IP:
        raise ValueError("Trop de demandes depuis cette connexion. Réessayez dans une heure.")
    SENDS[ip] = recent + [now]


def start(name, email, password):
    """Valide la saisie, envoie le code et renvoie l'identifiant d'attente."""
    name, email, password = core.check_new_user(name, email, password)
    now = time.time()
    for key, p in list(PENDING.items()):
        if now - p["sent"] > TTL:
            del PENDING[key]
    if any(p["email"] == email and now - p["sent"] < COOLDOWN for p in PENDING.values()):
        raise ValueError("Un code vient d'être envoyé. Réessayez dans une minute.")

    code = f"{secrets.randbelow(10**6):06d}"
    msg = EmailMessage()
    msg["From"], msg["To"] = email, email
    msg["Subject"] = "Confirmez votre adresse e-mail — ENSET Mohammedia"
    minutes = TTL // 60
    msg.set_content(
        f"Bonjour {name},\n\n"
        "Merci pour votre inscription à la plateforme de formation Python "
        "de l'ENSET Mohammedia.\n\n"
        f"Votre code de vérification : {code}\n\n"
        f"Ce code est valable {minutes} minutes. Ne le communiquez à personne.\n"
        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.\n\n"
        "Cordialement,\nL'équipe de formation — ENSET Mohammedia\n"
    )
    msg.add_alternative(
        f"""<!doctype html>
<html lang="fr"><body style="margin:0;background:#f3f4f6;font-family:Arial,sans-serif;color:#1f2937">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border-radius:8px">
<tr><td style="background:#1e3a8a;color:#ffffff;padding:20px 28px;font-size:18px;font-weight:bold;border-radius:8px 8px 0 0">ENSET Mohammedia</td></tr>
<tr><td style="padding:28px;font-size:15px;line-height:1.6">
<p>Bonjour {html.escape(name)},</p>
<p>Merci pour votre inscription à la plateforme de formation Python. Saisissez ce code pour confirmer votre adresse e-mail :</p>
<p style="text-align:center;font-size:32px;font-weight:bold;letter-spacing:8px;background:#eff6ff;padding:16px;border-radius:6px">{code}</p>
<p>Ce code est valable {minutes} minutes. Ne le communiquez à personne.</p>
<p style="color:#6b7280;font-size:13px">Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.</p>
<p>Cordialement,<br>L'équipe de formation</p>
</td></tr></table></td></tr></table></body></html>""",
        subtype="html",
    )
    core.deliver(msg)

    for key, p in list(PENDING.items()):
        if p["email"] == email:
            del PENDING[key]
    key = uuid.uuid4().hex
    PENDING[key] = {"name": name, "email": email, "hash": core.hashed(password),
                    "code": code, "sent": now, "tries": 0}
    return key


def confirm(key, code):
    """Crée le compte si le code est bon et renvoie son identifiant."""
    p = PENDING.get(key)
    if not p or time.time() - p["sent"] > TTL:
        PENDING.pop(key, None)
        raise ValueError("Code expiré. Recommencez l'inscription.")
    if not secrets.compare_digest(p["code"].encode(), (code or "").strip().encode()):
        p["tries"] += 1
        if p["tries"] >= MAX_TRIES:
            del PENDING[key]
            raise ValueError("Trop d'essais. Recommencez l'inscription.")
        raise ValueError("Code incorrect.")
    del PENDING[key]
    uid = uuid.uuid4().hex
    core.add_user(uid, p["name"], p["email"], password_hash=p["hash"])
    return uid


# ---------- Mot de passe oublié ----------
RESETS = {}     # identifiant -> demande en cours
REQUESTS = {}   # adresse -> heures des demandes récentes
MAX_PER_HOUR = 3


def start_reset(email):
    """Envoie un code si le compte existe. La réponse est la même dans les deux cas."""
    email = (email or "").strip().lower()
    now = time.time()
    for k in [k for k, v in REQUESTS.items() if now - v[-1] > 3600]:
        REQUESTS.pop(k, None)
    recent = [t for t in REQUESTS.get(email, []) if now - t < 3600]
    if recent and now - recent[-1] < COOLDOWN or len(recent) >= MAX_PER_HOUR:
        raise ValueError("Trop de demandes. Réessayez plus tard.")
    REQUESTS[email] = recent + [now]

    for k, p in list(RESETS.items()):
        if p["email"] == email or now - p["sent"] > TTL:
            del RESETS[k]
    key = uuid.uuid4().hex
    uid = next((i for i, u in core.load()["users"].items() if u["email"] == email), None)
    if not uid:
        return key

    code = f"{secrets.randbelow(10**6):06d}"
    msg = EmailMessage()
    msg["From"], msg["To"] = email, email
    msg["Subject"] = "Réinitialisation de votre mot de passe — ENSET Mohammedia"
    msg.set_content(
        "Bonjour,\n\n"
        "Une réinitialisation de votre mot de passe a été demandée.\n\n"
        f"Votre code : {code}\n\n"
        f"Ce code est valable {TTL // 60} minutes. Ne le communiquez à personne.\n"
        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message : "
        "votre mot de passe reste inchangé.\n\n"
        "Cordialement,\nL'équipe de formation — ENSET Mohammedia\n"
    )
    try:
        core.deliver(msg)
    except core.MAIL_ERRORS as e:
        print("Envoi du code impossible :", type(e).__name__)
        return key
    RESETS[key] = {"uid": uid, "email": email, "code": code, "sent": now, "tries": 0}
    return key


def reset(key, code, password):
    """Remplace le mot de passe si le code est bon."""
    core.check_password(password)
    p = RESETS.get(key)
    if not p or time.time() - p["sent"] > TTL:
        RESETS.pop(key, None)
        raise ValueError("Code incorrect ou expiré.")
    if not secrets.compare_digest(p["code"].encode(), (code or "").strip().encode()):
        p["tries"] += 1
        if p["tries"] >= MAX_TRIES:
            del RESETS[key]
        raise ValueError("Code incorrect ou expiré.")
    del RESETS[key]
    core.set_password(p["uid"], password)
    core.unlock_login(p["email"])
