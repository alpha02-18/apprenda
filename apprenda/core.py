import csv, functools, hashlib, io, json, math, os, random, re, secrets, smtplib, ssl, threading, time, unicodedata, uuid
from contextlib import contextmanager
from datetime import datetime
from email import message_from_bytes, policy
from email.message import EmailMessage
from sympy import Rational
from werkzeug.security import check_password_hash, generate_password_hash
from apprenda import certificate, config, database, message_store

DB = config.DEFAULT_DB_PATH
OUTBOX = config.DEFAULT_OUTBOX_PATH
MAIL_ERRORS = (OSError, ValueError, KeyError, smtplib.SMTPException)
PASS, MAX_TRIES, N = 70, 3, 5

# énoncé | bonne réponse | distracteur | distracteur | compétence | poids
RAW = {
"py": ("Bases de Python", None, """Type de 3/2 ?|float|int|str|Types|1
Type de [1,2] ?|list|tuple|set|Types|1
Quel type est immuable ?|tuple|list|dict|Types|2
Mot-clé d'une fonction ?|def|func|lambda_def|Fonctions|1
Retour d'une fonction sans return ?|None|0|False|Fonctions|2
Que collecte *args ?|Un tuple|Un dict|Un set|Fonctions|3
len(range(5)) vaut ?|5|4|6|Contrôle|1
Quitter une boucle ?|break|continue|pass|Contrôle|1
Résultat de 7 // 2 ?|3|3.5|4|Types|1
Attraper une erreur ?|try/except|if/else|with/as|Contrôle|2"""),
"data": ("Analyse de données", "py", """Moyenne de 2, 4, 9 ?|5|4|6|Statistiques|1
Médiane de 1, 3, 10 ?|3|4,7|10|Statistiques|1
Mesure de dispersion ?|Écart type|Mode|Médiane|Statistiques|2
Valeur sensible aux extrêmes ?|Moyenne|Médiane|Mode|Statistiques|2
Format tabulaire en texte ?|CSV|PNG|MP3|Données|1
Structure clé-valeur ?|dict|list|str|Données|1
Valeur manquante en pandas ?|NaN|Zero|Empty|Données|2
Graphique pour une évolution ?|Courbes|Secteurs|Nuage de mots|Visualisation|1
Graphique pour une distribution ?|Histogramme|Organigramme|Radar|Visualisation|2
Lien entre deux variables ?|Nuage de points|Secteurs|Jauge|Visualisation|3"""),
"cf": ("Calcul formel", "data", """Dérivée de x² ?|2x|x|x³/3|Dérivation|1
Dérivée de sin(x) ?|cos(x)|-cos(x)|-sin(x)|Dérivation|1
Dérivée de ln(x) ?|1/x|x|exp(x)|Dérivation|2
Dérivée de x·exp(x) ?|(x+1)·exp(x)|x·exp(x)|exp(x)|Dérivation|3
Primitive de 2x ?|x² + C|2 + C|2x² + C|Intégration|1
Intégrale de 0 à 1 de x ?|1/2|1|2|Intégration|2
Primitive de cos(x) ?|sin(x) + C|-sin(x) + C|tan(x) + C|Intégration|2
Développer (x+1)² ?|x²+2x+1|x²+1|x²+x+1|Algèbre|1
Factoriser x²-9 ?|(x-3)(x+3)|(x-3)²|(x-9)(x+1)|Algèbre|2
Racines de x²-5x+6 ?|2 et 3|1 et 6|-2 et -3|Algèbre|3"""),
}
MODULES = {m: {"title": t, "requires": r} for m, (t, r, _) in RAW.items()}
BANK = {}
for m, (_, _, block) in RAW.items():
    for i, line in enumerate(block.split("\n")):
        text, good, b, c, skill, w = line.split("|")
        BANK[f"{m}{i}"] = dict(text=text, good=good, options=[good, b, c], skill=skill, weight=int(w))


def load():
    return database.load_all(DB)


def save(db):
    database.save_all(db, DB)


NAME_MAX, EMAIL_MAX, PASSWORD_MIN, PASSWORD_MAX, SEED_MAX = 80, 254, 8, 128, 40
_EMAIL_RE = re.compile(r"[^\s@,;:<>()\[\]\"\\]+@[^\s@,;:<>()\[\]\"\\.]+(\.[^\s@,;:<>()\[\]\"\\.]+)+")


def _valid_email(email):
    return len(email) <= EMAIL_MAX and bool(_EMAIL_RE.fullmatch(email))


def _printable_on_certificate(name):
    try:
        name.encode("cp1252")
    except UnicodeEncodeError:
        return False
    return name.isprintable()


def check_password(password):
    if len(password or "") < PASSWORD_MIN:
        raise ValueError(f"Le mot de passe doit contenir au moins {PASSWORD_MIN} caractères.")
    if len(password) > PASSWORD_MAX:
        raise ValueError(f"Le mot de passe est limité à {PASSWORD_MAX} caractères.")


_USER_LOCK = threading.RLock()


def _serialized(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with _USER_LOCK:
            return func(*args, **kwargs)
    return wrapper


def _name_key(name):
    return " ".join(_fold(name).split())


def check_new_user(name, email, password=None, db=None, exclude_uid=None):
    db = db if db is not None else load()
    clean_name = " ".join((name or "").split())
    clean_email = (email or "").strip().lower()
    if not clean_name:
        raise ValueError("Le nom est obligatoire.")
    if len(clean_name) > NAME_MAX:
        raise ValueError(f"Le nom est limité à {NAME_MAX} caractères.")
    if not _printable_on_certificate(clean_name):
        raise ValueError("Écrivez votre nom en lettres latines, comme il apparaîtra sur le certificat.")
    name_k = _name_key(clean_name)
    if any(k != exclude_uid and _name_key(u.get("name")) == name_k for k, u in db["users"].items()):
        raise ValueError("Ce nom est déjà utilisé.")
    if not _valid_email(clean_email):
        raise ValueError("Adresse e-mail invalide.")
    if any(k != exclude_uid and u["email"] == clean_email for k, u in db["users"].items()):
        raise ValueError("Cette adresse e-mail est déjà utilisée.")
    if password is not None:
        check_password(password)
    return clean_name, clean_email, password


def add_user(uid, name, email, password=None, role="user", password_hash=None):
    with _USER_LOCK:
        db = load()
        clean_name, clean_email, password = check_new_user(name, email, password, db)
        rec = {
            "name": clean_name,
            "email": clean_email,
            "role": role,
            "attempts": [],
            "password": password_hash or (hashed(password) if password else None),
        }
        if database.using_postgres(DB):
            database.insert_user(uid, rec, DB)
        else:
            db["users"][uid] = rec
            save(db)


@_serialized
def set_password(uid, password):
    if database.using_postgres(DB):
        database.update_password(uid, hashed(password), DB)
    else:
        db = load()
        db["users"][uid]["password"] = hashed(password)
        save(db)


def hashed(password):
    return generate_password_hash(password, method="pbkdf2:sha256")


def password_stamp(user):
    return hashlib.sha256((user.get("password") or "").encode()).hexdigest()[:16]


def verify_password(user, password):
    return bool(user.get("password") and check_password_hash(user["password"], password or ""))


def login(email, password):
    clean_email = (email or "").strip().lower()
    if not clean_email or password is None:
        return None
    for uid, u in load()["users"].items():
        if u["email"] == clean_email and u.get("password"):
            return uid if check_password_hash(u["password"], password) else None
    return None


LOGIN_MAX_ATTEMPTS = 5
LOGIN_EMAIL_MAX_ATTEMPTS = 10
LOGIN_IP_MAX_ATTEMPTS = 20
LOGIN_WINDOW = 900  # 15 minutes

_LOGIN_LOCK = threading.RLock()
_LOGIN_FAILURES = {"pair": {}, "email": {}, "ip": {}}


def _prune_bucket(bucket, key, now):
    events = [ts for ts in bucket.get(key, ()) if now - ts < LOGIN_WINDOW]
    if events:
        bucket[key] = events
    else:
        bucket.pop(key, None)
    return events


def _login_buckets(email, ip):
    clean_email = (email or "").strip().lower()
    clean_ip = (ip or "").strip()
    buckets = [("pair", (clean_ip, clean_email), LOGIN_MAX_ATTEMPTS)]
    if clean_email:
        buckets.append(("email", clean_email, LOGIN_EMAIL_MAX_ATTEMPTS))
    if clean_ip:
        buckets.append(("ip", clean_ip, LOGIN_IP_MAX_ATTEMPTS))
    return buckets


def login_retry_after(email, ip=""):
    """Return remaining lockout seconds if login attempts exceed limits, else 0."""
    now = time.time()
    wait = 0
    with _LOGIN_LOCK:
        for name, key, limit in _login_buckets(email, ip):
            events = _prune_bucket(_LOGIN_FAILURES[name], key, now)
            if len(events) >= limit:
                oldest = events[0]
                remaining = max(1, math.ceil(LOGIN_WINDOW - (now - oldest)))
                if remaining > wait:
                    wait = remaining
    return wait


def record_login_failure(email, ip=""):
    """Record a failed login attempt and return remaining attempts before lockout."""
    now = time.time()
    with _LOGIN_LOCK:
        remaining = None
        for name, key, limit in _login_buckets(email, ip):
            bucket = _LOGIN_FAILURES[name]
            events = _prune_bucket(bucket, key, now)
            events.append(now)
            bucket[key] = events
            left = max(0, limit - len(events))
            remaining = left if remaining is None else min(remaining, left)
        return 0 if remaining is None else remaining


def clear_login_failures(email, ip=""):
    """Clear pair and email failure history after a successful login (keep IP quota intact)."""
    clean_email = (email or "").strip().lower()
    clean_ip = (ip or "").strip()
    with _LOGIN_LOCK:
        _LOGIN_FAILURES["pair"].pop((clean_ip, clean_email), None)
        if clean_email:
            _LOGIN_FAILURES["email"].pop(clean_email, None)


def unlock_login(email):
    clean_email = (email or "").strip().lower()
    with _LOGIN_LOCK:
        _LOGIN_FAILURES["email"].pop(clean_email, None)
        for key in [k for k in _LOGIN_FAILURES["pair"] if k[1] == clean_email]:
            del _LOGIN_FAILURES["pair"][key]


def reset_login_limits():
    """Clear all in-memory login failure counters (used by tests)."""
    with _LOGIN_LOCK:
        for bucket in _LOGIN_FAILURES.values():
            bucket.clear()


def learners(db):
    return {k: u for k, u in db["users"].items() if u.get("role", "user") == "user"}


@_serialized
def reset_attempts(uid):
    """Redonne des tentatives sur les modules non validés."""
    db = load()
    u = db["users"][uid]
    if database.using_postgres(DB):
        keep_modules = [m for m in MODULES if passed(u, m)]
        database.reset_unpassed_attempts(uid, keep_modules, DB)
    else:
        u["attempts"] = [a for a in u["attempts"] if passed(u, a["module"])]
        save(db)


@_serialized
def update_user(uid, name, email):
    """Update a learner's name and email with full validation and uniqueness checks."""
    db = load()
    if uid not in db["users"]:
        raise KeyError(uid)
    if db["users"][uid].get("role") == "admin":
        raise PermissionError("Un administrateur ne peut pas être modifié ici.")
    clean_name, clean_email, _ = check_new_user(name, email, password=None, db=db, exclude_uid=uid)
    if database.using_postgres(DB):
        database.update_user(uid, clean_name, clean_email, DB)
    else:
        db["users"][uid]["name"] = clean_name
        db["users"][uid]["email"] = clean_email
        save(db)
    return clean_name, clean_email


@_serialized
def delete_user(uid):
    db = load()
    if uid not in db["users"]:
        raise KeyError(uid)
    if db["users"][uid].get("role") == "admin":
        raise PermissionError("Un administrateur ne peut pas être supprimé ici.")
    message_store.delete_threads(DB, uid=uid)
    target = db["users"][uid]
    for ident in [target.get("cert"), *(target.get("module_certs") or {}).values()]:
        if ident:
            (OUTBOX / f"{ident}.eml").unlink(missing_ok=True)
    if database.using_postgres(DB):
        database.delete_user(uid, DB)
    else:
        removed = db["users"].pop(uid)
        cert = removed.get("cert")
        if cert:
            db.setdefault("certs", {}).pop(cert, None)
        save(db)


def ensure_accounts():
    """Crée l'administrateur initial si aucun compte administrateur n'existe."""
    db = load()
    changed = False
    for u in db["users"].values():
        if "role" not in u:
            u["role"] = "user"
            changed = True
    if changed:
        save(db)
    if not any(u.get("role") == "admin" for u in db["users"].values()):
        admin_email = (os.getenv("ADMIN_EMAIL") or "admin@example.com").strip().lower()
        if any(u.get("email") == admin_email for u in db["users"].values()):
            print(f"Avertissement : {admin_email} est déjà utilisé par un compte non administrateur.")
            return
        pwd = os.getenv("ADMIN_PASSWORD") or secrets.token_urlsafe(9)
        uid = "admin" if "admin" not in db["users"] else f"admin-{uuid.uuid4().hex[:8]}"
        admin_name = "Administrateur"
        existing_names = {_name_key(u.get("name")) for u in db["users"].values()}
        while _name_key(admin_name) in existing_names:
            admin_name = f"Administrateur {uuid.uuid4().hex[:4]}"
        add_user(uid, admin_name, admin_email, pwd, "admin")
        print(f"\nCompte admin : {admin_email} / {pwd}\nNotez ce mot de passe, il ne sera plus affiché.\n")


def attempts(user, mid):
    return [a for a in user["attempts"] if a["module"] == mid]


def passed(user, mid):
    return any(a["passed"] for a in attempts(user, mid))


def status(user, mid, locked=None):
    req, tries = MODULES[mid]["requires"], attempts(user, mid)
    if passed(user, mid):
        return "validé"
    closed = set(database.get_locked(DB)) if locked is None else set(locked)
    if mid in closed:
        return "fermé"
    if req and not passed(user, req):
        return "verrouillé"
    if any(not a["done"] for a in tries):
        return "en cours"
    return "épuisé" if len(tries) >= MAX_TRIES else "ouvert"


def options(attempt, qid):
    opts = BANK[qid]["options"][:]
    random.Random(f"{attempt['seed']}-{qid}").shuffle(opts)
    return opts


@_serialized
def start(uid, mid, seed=""):
    """Reprend la tentative ouverte, sinon en tire une nouvelle."""
    db = load()
    user = db["users"][uid]
    state = status(user, mid, locked=db.get("locked", []))
    if state == "en cours":
        return next(a for a in attempts(user, mid) if not a["done"])
    if state != "ouvert":
        raise PermissionError(f"Module {state} : impossible de lancer le quiz.")
    seed = " ".join((seed or "").split())
    if len(seed) > SEED_MAX:
        raise PermissionError(f"Le code d'examen est limité à {SEED_MAX} caractères.")
    if seed and any(a["seed"] == seed for a in attempts(user, mid)):
        raise PermissionError("Ce code d'examen a déjà été utilisé pour ce module. Choisissez-en un autre.")
    seed = seed or f"{mid}-{len(attempts(user, mid)) + 1}-{secrets.token_hex(3)}"
    ids = [q for q in BANK if q.rstrip("0123456789") == mid]
    a = dict(
        id=uuid.uuid4().hex[:8],
        module=mid,
        seed=seed,
        qids=random.Random(seed).sample(ids, N),
        answers={},
        done=False,
        passed=False,
        score=None,
        skills={},
        date="",
    )
    if database.using_postgres(DB):
        database.insert_attempt(uid, a, DB)
    else:
        user["attempts"].append(a)
        save(db)
    return a


def answer(uid, aid, answers, finish=False):
    a, complete = _record_answers(uid, aid, answers, finish)
    if complete:
        certify(uid)
    return a


@_serialized
def _record_answers(uid, aid, answers, finish):
    db = load()
    user = db["users"][uid]
    a = next((a for a in user["attempts"] if a["id"] == aid), None)
    if a is None:
        raise PermissionError("Cette tentative n'existe plus.")
    if a["done"]:
        raise PermissionError("Cette tentative est déjà terminée.")
    if a["module"] in db.get("locked", []):
        raise PermissionError("Ce quiz a été verrouillé par l’administrateur.")
    a["answers"].update({q: v for q, v in answers.items() if q in a["qids"] and v in BANK[q]["options"]})
    if finish:
        total, got, skills = 0, 0, {}
        for q in a["qids"]:
            item = BANK[q]
            w = item["weight"]
            ok = a["answers"].get(q) == item["good"]
            total += w
            got += w * ok
            s = skills.setdefault(item["skill"], [0, 0])
            s[0] += w * ok
            s[1] += w
        score = Rational(100 * got, total)  # calcul exact, sans erreur d'arrondi
        a.update(
            done=True,
            score=round(float(score), 1),
            passed=bool(score >= PASS),
            skills=skills,
            date=f"{datetime.now():%d/%m/%Y %H:%M}",
        )
    if database.using_postgres(DB):
        database.update_attempt(a, DB)
    else:
        save(db)
    return a, finish and all(passed(user, m) for m in MODULES)


def feedback(got, total):
    if not total:
        return "À revoir"
    r = got / total
    return "Acquise" if r >= 0.8 else "À consolider" if r >= 0.5 else "À revoir"


def certify(uid):
    user, created = _issue_final_certificate(uid)
    if created:
        send_mail(user)
    return user["cert"]


@_serialized
def _issue_final_certificate(uid):
    db = load()
    user = db["users"][uid]
    if not all(passed(user, m) for m in MODULES):
        raise PermissionError("Tous les modules doivent être validés.")
    if "cert" in user:
        return user, False
    user["cert"] = f"CERT-{uuid.uuid4().hex.upper()}"
    user["cert_date"] = datetime.now().strftime("%d/%m/%Y")
    if database.using_postgres(DB):
        database.set_final_cert(uid, user["cert"], user["cert_date"], DB)
    else:
        db.setdefault("certs", {})[user["cert"]] = uid
        save(db)
    return user, True


@_serialized
def set_lock(mid, locked):
    if database.using_postgres(DB):
        database.set_lock(mid, locked, DB)
        return
    db = load()
    closed = set(db.get("locked", []))
    closed.add(mid) if locked else closed.discard(mid)
    db["locked"] = sorted(closed)
    save(db)


def certify_module(mid):
    """Génère et transmet le certificat à tous ceux qui ont réussi le module."""
    new = _issue_module_certificates(mid)
    return len(new), _dispatch([_queue_certificate(u, mid) for u in new])


@_serialized
def _issue_module_certificates(mid):
    db = load()
    new = []
    today = datetime.now().strftime("%d/%m/%Y")
    pg = database.using_postgres(DB)
    for uid, u in learners(db).items():
        if passed(u, mid) and mid not in u.setdefault("module_certs", {}):
            cert_id = f"CERT-{uuid.uuid4().hex.upper()}"
            u["module_certs"][mid] = cert_id
            u.setdefault("module_cert_dates", {})[mid] = today
            if pg:
                database.insert_module_cert(uid, mid, cert_id, today, DB)
            new.append(u)
    if new and not pg:
        save(db)
    return new


def _issued_date(user, mid=None):
    if mid:
        stored = user.get("module_cert_dates", {}).get(mid)
        if stored:
            return stored
        candidates = [a.get("date", "") for a in attempts(user, mid) if a.get("passed") and a.get("date")]
    else:
        stored = user.get("cert_date")
        if stored:
            return stored
        candidates = [a.get("date", "") for a in user.get("attempts", []) if a.get("passed") and a.get("date")]
    if candidates:
        return candidates[-1].split(" ")[0]
    return None


def certificate_pdf(user, mid=None):
    titles = [MODULES[mid]["title"]] if mid else [m["title"] for m in MODULES.values()]
    ident = user["module_certs"][mid] if mid else user["cert"]
    return certificate.render(user["name"], titles, ident, issued_date=_issued_date(user, mid))


def smtp_source():
    """Return 'env' when SMTP credentials are configured, otherwise None."""
    return "env" if config.smtp_env_config() else None


def gmail_address():
    env_cfg = config.smtp_env_config()
    return env_cfg["username"] if env_cfg else None


def _smtp(email, password, host="smtp.gmail.com", port=587, use_tls=True):
    if port == 465 and not use_tls:
        s = smtplib.SMTP_SSL(host, port, timeout=15, context=ssl.create_default_context())
    else:
        s = smtplib.SMTP(host, port, timeout=15)
    try:
        if use_tls:
            s.starttls(context=ssl.create_default_context())
        s.login(email, password)
    except Exception:
        s.close()
        raise
    return s


def _set_sender(msg, cfg):
    del msg["From"]
    sender = cfg["from_addr"]
    msg["From"] = sender if "<" in sender else f"ENSET Mohammedia <{sender}>"


def _open_smtp(cfg):
    return _smtp(cfg["username"], cfg["password"], host=cfg["host"], port=cfg["port"], use_tls=cfg["use_tls"])


def deliver(msg):
    cfg = config.smtp_env_config()
    if not cfg:
        raise ValueError("Configuration SMTP manquante.")
    _set_sender(msg, cfg)
    with _open_smtp(cfg) as s:
        s.send_message(msg)


@contextmanager
def mail_session():
    cfg = config.smtp_env_config()
    if not cfg:
        raise ValueError("Configuration SMTP manquante.")
    current = {"smtp": _open_smtp(cfg)}

    def send(msg):
        _set_sender(msg, cfg)
        try:
            current["smtp"].send_message(msg)
        except smtplib.SMTPServerDisconnected:
            current["smtp"] = _open_smtp(cfg)
            current["smtp"].send_message(msg)

    try:
        yield send
    finally:
        try:
            current["smtp"].quit()
        except (OSError, smtplib.SMTPException):
            current["smtp"].close()


ASYNC_MAIL = True
_MAIL_LOCK = threading.Lock()


def _queue_certificate(user, mid=None):
    cert = user["module_certs"][mid] if mid else user["cert"]
    subject = f"Votre attestation « {MODULES[mid]['title']} »" if mid else "Votre certificat de réussite"
    msg = EmailMessage()
    msg["From"], msg["To"] = "formation@example.com", user["email"]
    msg["Subject"] = f"{subject} — ENSET Mohammedia"
    msg.set_content(
        f"Bonjour {user['name']},\n\n"
        "Félicitations pour votre réussite ! Vous trouverez votre certificat en pièce jointe.\n\n"
        "Cordialement,\nL'équipe de formation — ENSET Mohammedia\n"
    )
    msg.add_attachment(
        certificate_pdf(user, mid),
        maintype="application",
        subtype="pdf",
        filename=f"attestation-{mid}.pdf" if mid else "certificat.pdf",
    )
    OUTBOX.mkdir(exist_ok=True)
    path = OUTBOX / f"{cert}.eml"
    path.write_bytes(bytes(msg))
    return path


def _send_queued(paths):
    sent = failed = 0
    if not paths or not smtp_source():
        return sent, failed
    with _MAIL_LOCK:
        try:
            with mail_session() as send:
                for path in paths:
                    if not path.exists():
                        continue
                    try:
                        send(message_from_bytes(path.read_bytes(), policy=policy.default))
                        path.unlink(missing_ok=True)
                        sent += 1
                    except MAIL_ERRORS as e:
                        print("Envoi impossible, message en attente :", type(e).__name__)
                        failed += 1
        except MAIL_ERRORS as e:
            print("Connexion à la messagerie impossible :", type(e).__name__)
            failed = len(paths) - sent
    return sent, failed


def _dispatch(paths):
    if ASYNC_MAIL and paths and smtp_source():
        threading.Thread(target=_send_queued, args=(paths,), daemon=True).start()
        return None
    return _send_queued(paths)[0]


def send_mail(user, mid=None):
    """Met le certificat en file d'attente dans outbox/, puis tente l'envoi."""
    return _dispatch([_queue_certificate(user, mid)])


def send_pending():
    if not OUTBOX.exists():
        return 0, 0
    return _send_queued(sorted(OUTBOX.glob("*.eml")))


def _csv_safe(value):
    if value is None:
        return ""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value


def attempt_points(attempt):
    """Return exact weighted points (got, total) derived from an attempt's skills."""
    got = 0
    total = 0
    for pair in (attempt.get("skills") or {}).values():
        if pair and len(pair) >= 2:
            got += pair[0]
            total += pair[1]
    return got, total


def analytics(db):
    """Compute cohort performance analytics for the admin dashboard."""
    users = learners(db)
    total_learners = len(users)
    certified_count = sum("cert" in u for u in users.values())
    all_attempts = []
    done_attempts = []
    learner_stats = {}

    for uid, u in users.items():
        u_atts = u.get("attempts") or []
        u_done = [a for a in u_atts if a.get("done") and a.get("score") is not None]
        all_attempts.extend(u_atts)
        done_attempts.extend(u_done)
        passed_count = sum(passed(u, m) for m in MODULES)
        learner_stats[uid] = {
            "passed_count": passed_count,
            "progress_pct": round(100 * passed_count / len(MODULES)) if MODULES else 0,
            "avg_score": round(sum(a["score"] for a in u_done) / len(u_done), 1) if u_done else None,
            "completed": len(u_done),
        }

    by_module = []
    for mid, mod in MODULES.items():
        m_all = [a for a in all_attempts if a.get("module") == mid]
        m_done = [a for a in done_attempts if a.get("module") == mid]
        m_passed_users = sum(passed(u, mid) for u in users.values())
        by_module.append({
            "mid": mid,
            "title": mod["title"],
            "attempts": len(m_all),
            "completed": len(m_done),
            "passed_users": m_passed_users,
            "pass_rate": round(100 * m_passed_users / total_learners) if total_learners else 0,
            "avg_score": round(sum(a["score"] for a in m_done) / len(m_done), 1) if m_done else 0,
        })

    skill_totals = {}
    for a in done_attempts:
        for s_name, pair in (a.get("skills") or {}).items():
            if not pair or len(pair) < 2:
                continue
            acc = skill_totals.setdefault(s_name, [0, 0])
            acc[0] += pair[0]
            acc[1] += pair[1]
    by_skill = []
    for name, (got, total) in skill_totals.items():
        if total <= 0:
            continue
        by_skill.append({
            "name": name,
            "got": got,
            "total": total,
            "pct": round(100 * got / total),
            "label": feedback(got, total),
        })
    by_skill.sort(key=lambda s: (s["pct"], s["name"]))

    avg_score = round(sum(a["score"] for a in done_attempts) / len(done_attempts), 1) if done_attempts else 0
    pass_rate = round(100 * sum(1 for a in done_attempts if a.get("passed")) / len(done_attempts)) if done_attempts else 0

    # Donut segments for module breakdown
    palette = ("#3b82f6", "#14b8a6", "#f59e0b", "#8b5cf6")
    circumference = 2 * 3.14159265 * 54
    weights = [max(m["avg_score"], 0.0) for m in by_module]
    total_w = sum(weights)
    donut_segments = []
    acc_offset = 0.0
    for idx, m in enumerate(by_module):
        color = palette[idx % len(palette)]
        share = (weights[idx] / total_w) if total_w > 0 else (1.0 / len(by_module) if by_module else 0)
        seg_len = round(circumference * share, 2)
        gap = 3.0 if len(by_module) > 1 and seg_len > 6 else 0.0
        donut_segments.append({
            "mid": m["mid"],
            "title": m["title"],
            "avg_score": m["avg_score"],
            "pass_rate": m["pass_rate"],
            "color": color,
            "dash": f"{max(0.0, round(seg_len - gap, 2))} {round(circumference, 2)}",
            "offset": round(-acc_offset, 2),
        })
        acc_offset += seg_len

    # Performance timeline (6m, 1y, all) from attempt dates
    month_abbr = ("", "Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Août", "Sept", "Oct", "Nov", "Déc")
    now = datetime.now()
    monthly_scores = {}
    for a in done_attempts:
        raw_d = (a.get("date") or "").strip().split(" ")[0]
        dt = None
        for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(raw_d, fmt)
                break
            except ValueError:
                pass
        if dt is None:
            dt = now
        monthly_scores.setdefault((dt.year, dt.month), []).append(float(a["score"]))

    def _build_series(num_months):
        pts = []
        y, mo = now.year, now.month
        keys = []
        for _ in range(num_months):
            keys.append((y, mo))
            mo -= 1
            if mo == 0:
                mo = 12
                y -= 1
        keys.reverse()
        for ky, km in keys:
            vals = monthly_scores.get((ky, km))
            v = round(sum(vals) / len(vals), 1) if vals else None
            pts.append({"label": month_abbr[km], "value": v})
        return pts

    all_keys = sorted(monthly_scores.keys())
    if len(all_keys) >= 2:
        all_series = [
            {"label": f"{month_abbr[km]} {str(ky)[2:]}", "value": round(sum(monthly_scores[(ky, km)]) / len(monthly_scores[(ky, km)]), 1)}
            for ky, km in all_keys
        ]
    else:
        all_series = _build_series(6)

    timeline = {
        "6m": {"subtitle": "Sur les 6 derniers mois", "points": _build_series(6)},
        "1y": {"subtitle": "Sur les 12 derniers mois", "points": _build_series(12)},
        "all": {"subtitle": "Depuis le début de la formation", "points": all_series},
    }

    # Recent activity feed
    recent_activity = []
    for uid, u in users.items():
        if u.get("cert"):
            recent_activity.append({
                "kind": "cert",
                "title": f"Certificat délivré · {u['name']}",
                "date": u.get("cert_date") or "Récent",
            })
        for a in reversed(u.get("attempts") or []):
            if a.get("done") and a.get("score") is not None:
                m_title = MODULES.get(a.get("module"), {}).get("title", a.get("module", ""))
                score_txt = f"{round(float(a['score']), 1):g}".replace(".", ",")
                recent_activity.append({
                    "kind": "quiz" if a.get("passed") else "try",
                    "title": f"{'Module validé' if a.get('passed') else 'Tentative'} · {u['name']} ({m_title} · {score_txt} %)",
                    "date": a.get("date") or "Récent",
                })
                break
    def _activity_key(ev):
        for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
            try:
                return datetime.strptime(ev["date"], fmt)
            except ValueError:
                pass
        return datetime.min

    recent_activity.sort(key=_activity_key, reverse=True)
    if len(recent_activity) < 4:
        for uid, u in list(users.items())[:4]:
            if len(recent_activity) >= 4:
                break
            recent_activity.append({
                "kind": "user",
                "title": f"Apprenant inscrit · {u['name']}",
                "date": "Actif",
            })
    recent_activity = recent_activity[:4]

    return {
        "total_learners": total_learners,
        "certified_count": certified_count,
        "certified_rate": round(100 * certified_count / total_learners) if total_learners else 0,
        "total_attempts": len(all_attempts),
        "completed_attempts": len(done_attempts),
        "avg_score": avg_score,
        "pass_rate": pass_rate,
        "by_module": by_module,
        "by_skill": by_skill,
        "learner_stats": learner_stats,
        "donut_segments": donut_segments,
        "timeline": timeline,
        "recent_activity": recent_activity,
    }


def outbox_items():
    """Return pending queued email metadata from outbox/ without exposing attachments."""
    if not OUTBOX.exists():
        return []
    items = []
    for f in sorted(OUTBOX.glob("*.eml")):
        try:
            msg = message_from_bytes(f.read_bytes(), policy=policy.default)
            items.append({
                "filename": f.name,
                "to": (msg["To"] or "—").strip(),
                "subject": (msg["Subject"] or "Sans objet").strip(),
            })
        except (OSError, ValueError):
            items.append({
                "filename": f.name,
                "to": "—",
                "subject": "(fichier illisible)",
            })
    return items


def report_csv(user):
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["Apprenant", "Module", "Tentative", "Date", "Graine", "Score", "Points", "Validé", "Compétences", "Réponses", "Certificat"])
    seen = {}
    for a in user["attempts"]:
        seen[a["module"]] = n = seen.get(a["module"], 0) + 1
        skills = ", ".join(f"{k}: {feedback(*v)}" for k, v in a["skills"].items())
        replies = " / ".join(f"{BANK[q]['text']} → {a['answers'].get(q, '-')}" for q in a["qids"])
        state = ("oui" if a["passed"] else "non") if a["done"] else "en cours"
        score = a["score"] if a["done"] and a["score"] is not None else ""
        got, total = attempt_points(a)
        points = f"{got}/{total}" if a["done"] and total else ""
        cert_id = user.get("cert") or user.get("module_certs", {}).get(a["module"], "")
        w.writerow([
            _csv_safe(user["name"]),
            _csv_safe(MODULES[a["module"]]["title"]),
            n,
            _csv_safe(a["date"]),
            _csv_safe(a["seed"]),
            score,
            _csv_safe(points),
            state,
            _csv_safe(skills),
            _csv_safe(replies),
            _csv_safe(cert_id),
        ])
    return out.getvalue().encode("utf-8-sig")


def report_json(user):
    """Export learner report as UTF-8 JSON (strictly omitting password hashes)."""
    skill_totals = {}
    attempts_out = []
    for a in user.get("attempts", []):
        got, total = attempt_points(a)
        if a.get("done"):
            for k, v in (a.get("skills") or {}).items():
                if v and len(v) >= 2:
                    acc = skill_totals.setdefault(k, [0, 0])
                    acc[0] += v[0]
                    acc[1] += v[1]
        attempts_out.append({
            "id": a["id"],
            "module": a["module"],
            "module_title": MODULES[a["module"]]["title"],
            "seed": a["seed"],
            "date": a.get("date", ""),
            "done": bool(a.get("done")),
            "passed": bool(a.get("passed")),
            "score": a.get("score"),
            "points": f"{got}/{total}" if a.get("done") and total else None,
            "skills": {k: {"got": v[0], "total": v[1], "feedback": feedback(*v)} for k, v in (a.get("skills") or {}).items()},
            "answers": [
                {"question": BANK[q]["text"], "answer": a["answers"].get(q)}
                for q in a.get("qids", [])
            ],
        })
    skills_summary = {
        k: {"got": v[0], "total": v[1], "pct": round(100 * v[0] / v[1]) if v[1] else 0, "feedback": feedback(*v)}
        for k, v in skill_totals.items()
    }
    payload = {
        "learner": {"name": user["name"], "email": user["email"]},
        "progress_pct": round(100 * sum(passed(user, m) for m in MODULES) / len(MODULES)) if MODULES else 0,
        "modules_passed": [MODULES[m]["title"] for m in MODULES if passed(user, m)],
        "certificates": {
            "final": {"id": user.get("cert"), "date": user.get("cert_date")} if user.get("cert") else None,
            "modules": {
                m: {"id": cid, "date": (user.get("module_cert_dates") or {}).get(m)}
                for m, cid in (user.get("module_certs") or {}).items()
            },
        },
        "skills": skills_summary,
        "attempts": attempts_out,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def learner_status(user):
    """Classify a learner's overall status: validated, in_progress, failed, or not_started."""
    atts = user.get("attempts") or []
    passed_count = sum(passed(user, m) for m in MODULES)
    if MODULES and (passed_count == len(MODULES) or "cert" in user):
        return "validated", "Validé"
    if not atts:
        return "not_started", "Non commencé"
    has_open = any(not a.get("done") for a in atts)
    if passed_count > 0 or has_open:
        return "in_progress", "En cours"
    return "failed", "Non validé"


def learner_detail(uid, user, locked=None):
    """Structured learner details payload for the in-page detail modal."""
    atts = user.get("attempts") or []
    done_atts = [a for a in atts if a.get("done") and a.get("score") is not None]
    passed_count = sum(passed(user, m) for m in MODULES)
    status_key, status_label = learner_status(user)

    modules_out = []
    for mid, mod in MODULES.items():
        m_atts = attempts(user, mid)
        m_done = [a for a in m_atts if a.get("done") and a.get("score") is not None]
        best = round(max(a["score"] for a in m_done), 1) if m_done else None
        is_passed = passed(user, mid)
        has_open = any(not a.get("done") for a in m_atts)
        if is_passed:
            m_state, m_badge = "Validé", "ok"
        elif has_open:
            m_state, m_badge = "En cours", "bases"
        elif m_done:
            m_state, m_badge = "Non validé", "err"
        else:
            raw_st = status(user, mid, locked=locked)
            m_state = "Verrouillé" if raw_st in ("verrouillé", "fermé") else "Non commencé"
            m_badge = "neutral"
        cert_id = (user.get("module_certs") or {}).get(mid)
        modules_out.append({
            "mid": mid,
            "title": mod["title"],
            "passed": is_passed,
            "state": m_state,
            "badge": m_badge,
            "attempts": len(m_atts),
            "best_score": best,
            "cert_id": cert_id,
            "cert_href": f"/u/{uid}/certificat/{mid}.pdf" if cert_id else None,
        })

    skill_totals = {}
    attempts_out = []
    for a in atts:
        got, total = attempt_points(a)
        if a.get("done"):
            for k, v in (a.get("skills") or {}).items():
                if v and len(v) >= 2:
                    acc = skill_totals.setdefault(k, [0, 0])
                    acc[0] += v[0]
                    acc[1] += v[1]
        attempts_out.append({
            "id": a["id"],
            "module": a["module"],
            "module_title": MODULES.get(a["module"], {}).get("title", a["module"]),
            "date": a.get("date") or "—",
            "done": bool(a.get("done")),
            "passed": bool(a.get("passed")),
            "score": a.get("score"),
            "points": f"{got}/{total}" if a.get("done") and total else "—",
            "review_href": f"/u/{uid}/review/{a['id']}" if a.get("done") else None,
        })
    attempts_out.reverse()

    skills_out = []
    for name, (got, total) in skill_totals.items():
        if total <= 0:
            continue
        skills_out.append({
            "name": name,
            "got": got,
            "total": total,
            "pct": round(100 * got / total),
            "label": feedback(got, total),
        })
    skills_out.sort(key=lambda s: (s["pct"], s["name"]))

    final_cert = None
    if user.get("cert"):
        final_cert = {
            "id": user["cert"],
            "date": user.get("cert_date") or "",
            "href": f"/u/{uid}/certificat.pdf",
        }

    return {
        "uid": uid,
        "name": user["name"],
        "email": user["email"],
        "status_key": status_key,
        "status_label": status_label,
        "progress_pct": round(100 * passed_count / len(MODULES)) if MODULES else 0,
        "avg_score": round(sum(a["score"] for a in done_atts) / len(done_atts), 1) if done_atts else None,
        "total_attempts": len(atts),
        "completed_attempts": len(done_atts),
        "passed_count": passed_count,
        "total_modules": len(MODULES),
        "final_cert": final_cert,
        "module_certs_count": len(user.get("module_certs") or {}),
        "modules": modules_out,
        "skills": skills_out,
        "attempts": attempts_out,
        "space_href": f"/u/{uid}",
        "csv_href": f"/u/{uid}/bilan.csv",
    }


def _fold(value):
    text = unicodedata.normalize("NFD", str(value or "").lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch)).strip()


def bilan_rows(db, status_filter="all", module_filter="all", query=""):
    """Build filterable global bilan rows for the admin View Bilan page and CSV export."""
    stats = analytics(db)["learner_stats"]
    locked = db.get("locked", [])
    q = _fold(query)
    rows = []
    counts = {"all": 0, "validated": 0, "in_progress": 0, "failed": 0, "not_started": 0}

    for uid, u in learners(db).items():
        st = stats[uid]
        s_key, s_label = learner_status(u)
        counts["all"] += 1
        counts[s_key] += 1

        mod_states = {}
        for mid in MODULES:
            m_atts = attempts(u, mid)
            m_done = [a for a in m_atts if a.get("done") and a.get("score") is not None]
            best = round(max(a["score"] for a in m_done), 1) if m_done else None
            if passed(u, mid):
                ms_key, ms_label, ms_badge = "passed", f"{best}%" if best is not None else "Validé", "ok"
            elif any(not a.get("done") for a in m_atts):
                ms_key, ms_label, ms_badge = "in_progress", "En cours", "bases"
            elif m_done:
                ms_key, ms_label, ms_badge = "failed", f"{best}%", "err"
            else:
                ms_key, ms_label, ms_badge = "none", "Non fait", "neutral"
            mod_states[mid] = {
                "key": ms_key,
                "label": ms_label,
                "badge": ms_badge,
                "best_score": best,
                "attempts": len(m_atts),
            }

        if status_filter and status_filter != "all" and s_key != status_filter:
            continue
        if module_filter and module_filter != "all" and ":" in module_filter:
            f_mid, f_state = module_filter.split(":", 1)
            if f_mid in mod_states:
                cur_key = mod_states[f_mid]["key"]
                if f_state == "passed" and cur_key != "passed":
                    continue
                if f_state == "not_passed" and cur_key == "passed":
                    continue
                if f_state == "failed" and cur_key != "failed":
                    continue
                if f_state == "none" and cur_key != "none":
                    continue
        if q and q not in _fold(f"{u['name']} {u['email']}"):
            continue

        rows.append({
            "uid": uid,
            "user": u,
            "name": u["name"],
            "email": u["email"],
            "status_key": s_key,
            "status_label": s_label,
            "progress_pct": st["progress_pct"],
            "avg_score": st["avg_score"],
            "attempts_count": len(u.get("attempts") or []),
            "passed_count": st["passed_count"],
            "mod_states": mod_states,
            "cert": u.get("cert"),
            "cert_date": u.get("cert_date"),
            "module_certs": u.get("module_certs") or {},
        })
    return rows, counts


def global_report_csv(db, status_filter="all", module_filter="all", query=""):
    """Export cohort-wide (or filtered) learner summary CSV for administrators."""
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow([
        "Nom", "E-mail", "Statut", "Modules validés", "Progression (%)",
        "Tentatives", "Score moyen (%)", "Certificat final", "Date certificat",
    ])
    rows, _counts = bilan_rows(db, status_filter=status_filter, module_filter=module_filter, query=query)
    for row in rows:
        u = row["user"]
        mod_names = ", ".join(MODULES[m]["title"] for m in MODULES if passed(u, m))
        w.writerow([
            _csv_safe(row["name"]),
            _csv_safe(row["email"]),
            _csv_safe(row["status_label"]),
            _csv_safe(mod_names),
            row["progress_pct"],
            row["attempts_count"],
            row["avg_score"] if row["avg_score"] is not None else "",
            _csv_safe(row["cert"] or ""),
            _csv_safe(row["cert_date"] or ""),
        ])
    return out.getvalue().encode("utf-8-sig")


def init_app_data():
    """Initialize schema (when PostgreSQL is configured) and ensure an admin account exists."""
    database.init_schema(DB)
    ensure_accounts()
