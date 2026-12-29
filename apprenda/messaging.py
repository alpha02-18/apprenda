"""Messagerie : destinataires, pièces jointes, limites d'envoi et copies par e-mail."""
import html
import re
import threading
import time
import unicodedata
import uuid
from datetime import timedelta
from email.message import EmailMessage

from apprenda import config, core, message_store as store

SUBJECT_MAX = 150
BODY_MAX = 5000
MAX_FILES = 5
MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_TOTAL_SIZE = 10 * 1024 * 1024
MAX_REQUEST_SIZE = MAX_TOTAL_SIZE + 512 * 1024
EMAILS_PER_DAY = 450

WINDOW_MESSAGES = 600
WINDOW_FILES = 3600
LIMITS = {
    "user": {"messages": 10, "files": 20},
    "admin": {"messages": 30, "files": 100},
}

OFFICE = "application/vnd.openxmlformats-officedocument."
FILE_TYPES = {
    "png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    "jpg": ("image/jpeg", b"\xff\xd8\xff"),
    "jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    "gif": ("image/gif", b"GIF8"),
    "webp": ("image/webp", b"RIFF"),
    "pdf": ("application/pdf", b"%PDF-"),
    "docx": (OFFICE + "wordprocessingml.document", b"PK\x03\x04"),
    "xlsx": (OFFICE + "spreadsheetml.sheet", b"PK\x03\x04"),
    "pptx": (OFFICE + "presentationml.presentation", b"PK\x03\x04"),
    "txt": ("text/plain", None),
    "csv": ("text/csv", None),
    "py": ("text/x-python", None),
    "ipynb": ("application/x-ipynb+json", None),
}
ACCEPT = ",".join("." + ext for ext in FILE_TYPES)

_LOCK = threading.RLock()
_HITS = {}
_SENDING = set()
ASYNC_EMAIL = True


def reset_limits():
    with _LOCK:
        _HITS.clear()
        _SENDING.clear()


def _check_rate(uid, role, file_count):
    now = time.time()
    limits = LIMITS["admin" if role == "admin" else "user"]
    with _LOCK:
        sent = [t for t in _HITS.get((uid, "messages"), []) if now - t < WINDOW_MESSAGES]
        files = [t for t in _HITS.get((uid, "files"), []) if now - t < WINDOW_FILES]
        if len(sent) >= limits["messages"]:
            wait = max(1, int((WINDOW_MESSAGES - (now - sent[0])) // 60) + 1)
            raise ValueError(f"Trop de messages envoyés. Réessayez dans {wait} min.")
        if file_count and len(files) + file_count > limits["files"]:
            raise ValueError("Trop de fichiers envoyés pour le moment. Réessayez dans une heure.")
        _HITS[(uid, "messages")] = sent + [now]
        _HITS[(uid, "files")] = files + [now] * file_count


def _clean_name(name):
    name = unicodedata.normalize("NFC", (name or "").replace("\\", "/").split("/")[-1])
    name = "".join(ch for ch in name if ch.isprintable() and ch not in '<>:"|?*').strip(" .")
    stem, dot, ext = name.rpartition(".")
    return f"{(stem or 'fichier')[:80]}.{ext.lower()}" if dot else ""


def read_files(uploads):
    uploads = [f for f in uploads if f and f.filename]
    if len(uploads) > MAX_FILES:
        raise ValueError(f"Vous pouvez joindre {MAX_FILES} fichiers au maximum.")
    files, total = [], 0
    for upload in uploads:
        name = _clean_name(upload.filename)
        ext = name.rpartition(".")[2]
        if ext not in FILE_TYPES:
            raise ValueError(f"Type de fichier non accepté : {upload.filename[:80]}")
        data = upload.stream.read(MAX_FILE_SIZE + 1)
        if not data:
            raise ValueError(f"Le fichier {name} est vide.")
        if len(data) > MAX_FILE_SIZE:
            raise ValueError(f"Le fichier {name} dépasse {MAX_FILE_SIZE // 1024 // 1024} Mo.")
        mime, magic = FILE_TYPES[ext]
        valid = data.startswith(magic) if magic else b"\x00" not in data
        if ext == "webp":
            valid = valid and data[8:12] == b"WEBP"
        if not valid:
            raise ValueError(f"Le contenu du fichier {name} ne correspond pas à son type.")
        total += len(data)
        if total > MAX_TOTAL_SIZE:
            raise ValueError(f"Les pièces jointes dépassent {MAX_TOTAL_SIZE // 1024 // 1024} Mo au total.")
        files.append({"id": uuid.uuid4().hex, "name": name, "mime": mime, "size": len(data), "data": data})
    return files


def _clean_subject(subject):
    subject = " ".join((subject or "").split())
    if not subject:
        raise ValueError("L'objet est obligatoire.")
    if len(subject) > SUBJECT_MAX:
        raise ValueError(f"L'objet est limité à {SUBJECT_MAX} caractères.")
    return subject


def _clean_body(body):
    body = (body or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not body:
        raise ValueError("Le message est vide.")
    if len(body) > BODY_MAX:
        raise ValueError(f"Le message est limité à {BODY_MAX} caractères.")
    return body


def groups(db):
    people = core.learners(db)
    by_status = {"in_progress": [], "validated": [], "failed": [], "not_started": []}
    for uid, user in people.items():
        by_status[core.learner_status(user)[0]].append(uid)
    out = [
        {"key": "status:in_progress", "label": "Apprenants en cours", "uids": by_status["in_progress"]},
        {"key": "status:validated", "label": "Formation validée", "uids": by_status["validated"]},
        {"key": "status:failed", "label": "Apprenants non validés", "uids": by_status["failed"]},
        {"key": "status:not_started", "label": "Pas encore commencé", "uids": by_status["not_started"]},
    ]
    for mid, module in core.MODULES.items():
        done = [uid for uid, user in people.items() if core.passed(user, mid)]
        out.append({"key": f"passed:{mid}", "label": f"Ont validé « {module['title']} »", "uids": done})
        out.append({
            "key": f"open:{mid}", "label": f"N'ont pas validé « {module['title']} »",
            "uids": [uid for uid in people if uid not in done],
        })
    return out


def resolve_recipients(db, mode, chosen=(), group=""):
    people = core.learners(db)
    if mode == "all":
        uids, label = list(people), "Tous les apprenants"
    elif mode == "group":
        found = next((g for g in groups(db) if g["key"] == group), None)
        if not found:
            raise ValueError("Choisissez un groupe.")
        uids, label = found["uids"], found["label"]
    else:
        uids = [uid for uid in dict.fromkeys(chosen) if uid in people]
        label = people[uids[0]]["name"] if len(uids) == 1 else f"{len(uids)} apprenants choisis"
    if not uids:
        raise ValueError("Choisissez au moins un destinataire.")
    return uids, label


def _check_email_quota(count):
    if not core.smtp_source():
        raise ValueError("L'envoi par e-mail n'est pas disponible. Décochez l'option e-mail pour continuer.")
    left = EMAILS_PER_DAY - store.emails_since(store.now() - timedelta(days=1), core.DB)
    if count > left:
        raise ValueError(
            f"Limite de {EMAILS_PER_DAY} e-mails par jour : il en reste {max(0, left)}. "
            "Réduisez le nombre de destinataires ou décochez l'option e-mail."
        )


def _message(thread_id, sender, body, files, email, batch_id=None, moment=None):
    return {
        "id": uuid.uuid4().hex,
        "thread_id": thread_id,
        "batch_id": batch_id,
        "sender_name": sender["name"],
        "from_admin": sender["role"] == "admin",
        "body": body,
        "files": [{k: f[k] for k in ("id", "name", "mime", "size")} for f in files],
        "email_status": "pending" if email else "",
        "created_at": moment or store.now(),
    }


def send_to(db, sender_uid, uids, label, subject, body, uploads, email=False):
    sender = db["users"][sender_uid]
    subject, body = _clean_subject(subject), _clean_body(body)
    files = read_files(uploads)
    if email:
        _check_email_quota(len(uids))
    _check_rate(sender_uid, "admin", len(files))
    moment = store.now()
    batch = {
        "id": uuid.uuid4().hex, "subject": subject, "target": label,
        "sender_name": sender["name"], "created_at": moment,
    }
    threads = [{"id": uuid.uuid4().hex, "uid": uid, "subject": subject, "created_at": moment} for uid in uids]
    messages = [_message(t["id"], sender, body, files, email, batch["id"], moment) for t in threads]
    store.add_messages(messages, core.DB, threads=threads, batch=batch, files=files)
    if email:
        _start_emails([
            {"id": m["id"], "user": db["users"][t["uid"]], "subject": subject, "message": m}
            for m, t in zip(messages, threads)
        ])
    return batch["id"]


def write_to_admins(db, uid, subject, body, uploads):
    sender = db["users"][uid]
    subject, body = _clean_subject(subject), _clean_body(body)
    files = read_files(uploads)
    _check_rate(uid, "user", len(files))
    thread = {"id": uuid.uuid4().hex, "uid": uid, "subject": subject, "created_at": store.now()}
    store.add_messages(
        [_message(thread["id"], sender, body, files, False)], core.DB, threads=[thread], files=files
    )
    return thread["id"]


def reply(db, sender_uid, thread, body, uploads, email=False):
    sender = db["users"][sender_uid]
    body = _clean_body(body)
    files = read_files(uploads)
    email = bool(email and sender["role"] == "admin")
    if email:
        _check_email_quota(1)
    _check_rate(sender_uid, sender["role"], len(files))
    message = _message(thread["id"], sender, body, files, email)
    store.add_messages([message], core.DB, files=files)
    if email:
        _start_emails([{
            "id": message["id"], "user": db["users"][thread["uid"]],
            "subject": f"Re : {thread['subject']}", "message": message,
        }])


def email_state(message):
    status = message["email_status"]
    if status == "pending" and message["id"] not in _SENDING:
        return "failed"
    return status


def retry(db, messages, subject):
    jobs = [
        {"id": m["id"], "user": db["users"][m["uid"]], "subject": subject, "message": m}
        for m in messages if email_state(m) == "failed" and m["uid"] in db["users"]
    ]
    if not jobs:
        return 0
    if not core.smtp_source():
        raise ValueError("L'envoi par e-mail n'est pas disponible.")
    for job in jobs:
        store.set_email_status(job["id"], "pending", core.DB)
    _start_emails(jobs)
    return len(jobs)


def _build_email(job, blobs):
    message, name = job["message"], job["user"]["name"]
    url = config.app_url()
    where = f"Pour répondre, ouvrez la Messagerie de votre espace : {url}/messages" if url else (
        "Pour répondre, connectez-vous à la plateforme puis ouvrez la Messagerie."
    )
    msg = EmailMessage()
    msg["To"], msg["Subject"] = job["user"]["email"], job["subject"]
    msg.set_content(
        f"Bonjour {name},\n\n{message['body']}\n\n{message['sender_name']}\nENSET Mohammedia\n\n{where}\n"
    )
    body = html.escape(message["body"]).replace("\n", "<br>")
    link = (
        f'<p style="margin:24px 0 0"><a href="{html.escape(url)}/messages" style="background:#134a7e;color:#ffffff;'
        'padding:10px 18px;border-radius:6px;text-decoration:none;font-weight:bold">Répondre dans la Messagerie</a></p>'
        if url else f'<p style="margin:24px 0 0;color:#5b6b82;font-size:13px">{where}</p>'
    )
    msg.add_alternative(
        f"""<!doctype html>
<html lang="fr"><body style="margin:0;background:#f6f9fc;font-family:Arial,sans-serif;color:#0f172a">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px">
<tr><td style="background:#134a7e;color:#ffffff;padding:18px 26px;font-size:17px;font-weight:bold;border-radius:8px 8px 0 0">ENSET Mohammedia</td></tr>
<tr><td style="padding:26px;font-size:15px;line-height:1.6"><p style="margin-top:0">Bonjour {html.escape(name)},</p>
<p>{body}</p><p style="margin-bottom:0">{html.escape(message['sender_name'])}<br>ENSET Mohammedia</p>{link}</td></tr>
</table></td></tr></table></body></html>""",
        subtype="html",
    )
    for f in message["files"]:
        maintype, subtype = f["mime"].split("/", 1)
        msg.add_attachment(blobs[f["id"]], maintype=maintype, subtype=subtype, filename=f["name"])
    return msg


def _start_emails(jobs):
    db_path = core.DB
    with _LOCK:
        _SENDING.update(job["id"] for job in jobs)
    if ASYNC_EMAIL:
        threading.Thread(target=_send_emails, args=(jobs, db_path), daemon=True).start()
    else:
        _send_emails(jobs, db_path)


def _send_emails(jobs, db_path):
    try:
        blobs = {}
        for f in jobs[0]["message"]["files"]:
            stored = store.get_file(f["id"], db_path)
            if stored:
                blobs[f["id"]] = stored["data"]
        with core.mail_session() as send:
            for job in jobs:
                try:
                    send(_build_email(job, blobs))
                    status = "sent"
                except core.MAIL_ERRORS as e:
                    print("Envoi d'un message impossible :", type(e).__name__)
                    status = "failed"
                store.set_email_status(job["id"], status, db_path)
                with _LOCK:
                    _SENDING.discard(job["id"])
    except Exception as e:
        print("Envoi des messages interrompu :", type(e).__name__)
        for job in jobs:
            if job["id"] in _SENDING:
                store.set_email_status(job["id"], "failed", db_path)
    finally:
        with _LOCK:
            _SENDING.difference_update(job["id"] for job in jobs)


def search(threads, db, query, admin):
    needle = core._fold(query)
    if not needle:
        return threads
    out = []
    for t in threads:
        user = db["users"].get(t["uid"], {})
        who = f"{user.get('name', '')} {user.get('email', '')}" if admin else ""
        if needle in core._fold(f"{who} {t['subject']} {t['last_body']}"):
            out.append(t)
    return out


def format_when(moment):
    local = moment.astimezone()
    today = store.now().astimezone().date()
    return local.strftime("%H:%M" if local.date() == today else "%d/%m/%Y")


def format_full(moment):
    return moment.astimezone().strftime("%d/%m/%Y à %H:%M")


def format_size(size):
    if size < 1024 * 1024:
        return f"{max(1, round(size / 1024))} Ko"
    return f"{size / 1024 / 1024:.1f} Mo".replace(".", ",")


def initials(name):
    parts = re.findall(r"\w+", name or "")
    return "".join(p[0] for p in parts[:2]).upper() or "?"
