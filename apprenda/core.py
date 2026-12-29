import csv, io, json, os, random, secrets, smtplib, ssl, unicodedata, uuid
from datetime import datetime
from email import message_from_bytes, policy
from email.message import EmailMessage
from cryptography.fernet import Fernet, InvalidToken
from sympy import Rational
from werkzeug.security import check_password_hash, generate_password_hash
from apprenda import certificate, config, database

DB = config.DEFAULT_DB_PATH
OUTBOX = config.DEFAULT_OUTBOX_PATH
MAIL_ERRORS = (OSError, ValueError, KeyError, smtplib.SMTPException, InvalidToken)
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


def _valid_email(email):
    local, sep, domain = email.partition("@")
    return bool(
        sep
        and local
        and domain
        and " " not in email
        and "@" not in domain
        and "." in domain
        and not domain.startswith(".")
        and not domain.endswith(".")
    )


def check_new_user(name, email, password=None, db=None):
    db = db if db is not None else load()
    clean_name = (name or "").strip()
    clean_email = (email or "").strip().lower()
    if not clean_name:
        raise ValueError("Le nom est obligatoire.")
    if not _valid_email(clean_email):
        raise ValueError("Adresse e-mail invalide.")
    if any(u["email"] == clean_email for u in db["users"].values()):
        raise ValueError("Cette adresse e-mail est déjà utilisée.")
    if password is not None and len(password) < 8:
        raise ValueError("Le mot de passe doit contenir au moins 8 caractères.")
    return clean_name, clean_email, password


def add_user(uid, name, email, password=None, role="user", password_hash=None):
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


def set_password(uid, password):
    if database.using_postgres(DB):
        database.update_password(uid, hashed(password), DB)
    else:
        db = load()
        db["users"][uid]["password"] = hashed(password)
        save(db)


def hashed(password):
    return generate_password_hash(password, method="pbkdf2:sha256")


def login(email, password):
    clean_email = (email or "").strip().lower()
    if not clean_email or password is None:
        return None
    for uid, u in load()["users"].items():
        if u["email"] == clean_email and u.get("password"):
            return uid if check_password_hash(u["password"], password) else None
    return None


def learners(db):
    return {k: u for k, u in db["users"].items() if u.get("role", "user") == "user"}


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


def delete_user(uid):
    db = load()
    if uid not in db["users"]:
        raise KeyError(uid)
    if db["users"][uid].get("role") == "admin":
        raise PermissionError("Un administrateur ne peut pas être supprimé ici.")
    if database.using_postgres(DB):
        database.delete_user(uid, DB)
    else:
        removed = db["users"].pop(uid)
        cert = removed.get("cert")
        if cert:
            db.setdefault("certs", {}).pop(cert, None)
        save(db)


def ensure_accounts():
    """Crée l'administrateur et complète les comptes de l'ancienne version."""
    db = load()
    changed = False
    for u in db["users"].values():
        if "role" not in u:
            u["role"] = "user"
            changed = True
        email = u.get("email", "")
        if email.endswith("@example.com") and "è" in email:
            u["email"] = email.replace("è", "e")
            changed = True
        if not u.get("password"):
            u["password"] = hashed("demo1234")  # comptes fictifs uniquement
            changed = True
    if changed:
        save(db)
    if not any(u.get("role") == "admin" for u in db["users"].values()):
        admin_email = "admin@example.com"
        if any(u.get("email") == admin_email for u in db["users"].values()):
            print(f"Avertissement : {admin_email} est déjà utilisé par un compte non administrateur.")
            return
        pwd = os.getenv("ADMIN_PASSWORD") or secrets.token_urlsafe(9)
        uid = "admin" if "admin" not in db["users"] else f"admin-{uuid.uuid4().hex[:8]}"
        add_user(uid, "Administrateur", admin_email, pwd, "admin")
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


def start(uid, mid, seed=""):
    """Reprend la tentative ouverte, sinon en tire une nouvelle."""
    db = load()
    user = db["users"][uid]
    state = status(user, mid, locked=db.get("locked", []))
    if state == "en cours":
        return next(a for a in attempts(user, mid) if not a["done"])
    if state != "ouvert":
        raise PermissionError(f"Module {state} : impossible de lancer le quiz.")
    seed = seed or f"{uid}-{mid}-{len(attempts(user, mid)) + 1}"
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
    db = load()
    user = db["users"][uid]
    a = next(a for a in user["attempts"] if a["id"] == aid)
    if a["done"]:
        raise PermissionError("Cette tentative est déjà terminée.")
    if a["module"] in db.get("locked", []):
        raise PermissionError("Ce quiz a été verrouillé par l’administrateur.")
    a["answers"].update({q: v for q, v in answers.items() if q in a["qids"]})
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
    if finish and all(passed(user, m) for m in MODULES):
        certify(uid)
    return a


def feedback(got, total):
    if not total:
        return "À revoir"
    r = got / total
    return "Acquise" if r >= 0.8 else "À consolider" if r >= 0.5 else "À revoir"


def certify(uid):
    db = load()
    user = db["users"][uid]
    if not all(passed(user, m) for m in MODULES):
        raise PermissionError("Tous les modules doivent être validés.")
    if "cert" not in user:
        user["cert"] = f"CERT-{uuid.uuid4().hex.upper()}"
        user["cert_date"] = datetime.now().strftime("%d/%m/%Y")
        if database.using_postgres(DB):
            database.set_final_cert(uid, user["cert"], user["cert_date"], DB)
        else:
            db.setdefault("certs", {})[user["cert"]] = uid
            save(db)
        send_mail(user)
    return user["cert"]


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
    if not pg:
        save(db)
    return len(new), sum(send_mail(u, mid) for u in new)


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


def _cipher():
    key = DB.with_name("mail.key")
    if not key.exists():
        key.write_bytes(Fernet.generate_key())
    return Fernet(key.read_bytes())


def _smtp_json_data():
    f = DB.with_name("smtp.json")
    if not f.exists():
        return None
    try:
        data = json.loads(f.read_text("utf-8"))
        return data if isinstance(data, dict) and data.get("email") and data.get("password") else None
    except (OSError, ValueError):
        return None


def smtp_source():
    """Return 'admin', 'env', or None depending on where SMTP credentials come from."""
    if _smtp_json_data():
        return "admin"
    if config.smtp_env_config():
        return "env"
    return None


def gmail_address():
    data = _smtp_json_data()
    if data:
        return data["email"]
    env_cfg = config.smtp_env_config()
    return env_cfg["username"] if env_cfg else None


def _smtp_settings():
    data = _smtp_json_data()
    if data:
        return {
            "host": "smtp.gmail.com",
            "port": 587,
            "use_tls": True,
            "username": data["email"],
            "password": _cipher().decrypt(data["password"].encode()).decode(),
            "from_addr": data["email"],
        }
    return config.smtp_env_config()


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


def connect_gmail(email, password):
    """Vérifie la connexion avant d'enregistrer le mot de passe chiffré."""
    email, password = (email or "").strip(), "".join((password or "").split())
    with _smtp(email, password):
        pass
    DB.with_name("smtp.json").write_text(
        json.dumps({"email": email, "password": _cipher().encrypt(password.encode()).decode()}),
        "utf-8",
    )


def disconnect_gmail():
    DB.with_name("smtp.json").unlink(missing_ok=True)


def deliver(msg):
    cfg = _smtp_settings()
    if not cfg:
        raise ValueError("Configuration SMTP manquante.")
    del msg["From"]
    sender = cfg["from_addr"]
    msg["From"] = sender if "<" in sender else f"ENSET Mohammedia <{sender}>"
    with _smtp(cfg["username"], cfg["password"], host=cfg["host"], port=cfg["port"], use_tls=cfg["use_tls"]) as s:
        s.send_message(msg)


def send_mail(user, mid=None):
    """Envoie par SMTP/.env ou Gmail connecté, sinon met le message en attente dans outbox/."""
    cert = user["module_certs"][mid] if mid else user["cert"]
    msg = EmailMessage()
    msg["From"], msg["To"] = "formation@example.com", user["email"]
    msg["Subject"] = "Votre certificat de réussite — ENSET Mohammedia"
    msg.set_content(
        f"Bonjour {user['name']},\n\n"
        "Félicitations pour votre réussite ! Vous trouverez votre certificat en pièce jointe.\n\n"
        "Cordialement,\nL'équipe de formation — ENSET Mohammedia\n"
    )
    msg.add_attachment(
        certificate_pdf(user, mid),
        maintype="application",
        subtype="pdf",
        filename="certificat.pdf",
    )
    if gmail_address():
        try:
            deliver(msg)
            return True
        except MAIL_ERRORS as e:
            print("Envoi impossible, message en attente :", type(e).__name__)
    OUTBOX.mkdir(exist_ok=True)
    (OUTBOX / f"{cert}.eml").write_bytes(bytes(msg))
    return False


def send_pending():
    if not gmail_address():
        return 0, 0
    sent = failed = 0
    for f in OUTBOX.glob("*.eml"):
        try:
            msg = message_from_bytes(f.read_bytes(), policy=policy.default)
        except (OSError, ValueError):
            failed += 1
            continue
        to_addr = (msg["To"] or "").strip()
        if to_addr.endswith("@example.com"):
            continue  # comptes fictifs
        try:
            deliver(msg)
            f.unlink()
            sent += 1
        except MAIL_ERRORS:
            failed += 1
    return sent, failed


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


def send_test_email(recipient=None):
    """Send a short test email using active SMTP configuration."""
    target = (recipient or gmail_address() or "").strip()
    if not target:
        raise ValueError("Aucune adresse destinataire configurée.")
    msg = EmailMessage()
    msg["From"] = target
    msg["To"] = target
    msg["Subject"] = "Vérification de la messagerie — ENSET Mohammedia"
    msg.set_content("La messagerie de la plateforme de formation Python est correctement configurée.")
    deliver(msg)
    return True, target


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


def _make_demo_attempt(uid, mid, try_num, outcome):
    """Build a deterministic attempt dict matching core.start()/core.answer() rules."""
    seed = f"{uid}-{mid}-{try_num}"
    ids = [q for q in BANK if q.rstrip("0123456789") == mid]
    qids = random.Random(seed).sample(ids, N)
    answers = {}
    if outcome == "partial":
        for q in qids[:2]:
            answers[q] = BANK[q]["good"]
        return {
            "id": uuid.uuid5(uuid.NAMESPACE_DNS, f"apprenda-{seed}").hex[:8],
            "module": mid,
            "seed": seed,
            "qids": qids,
            "answers": answers,
            "done": False,
            "passed": False,
            "score": None,
            "skills": {},
            "date": "",
        }
    for idx, q in enumerate(qids):
        if outcome == "pass":
            answers[q] = BANK[q]["good"]
        elif outcome == "fail":
            answers[q] = BANK[q]["options"][1] if idx != 0 else BANK[q]["good"]
        else:  # fail_all
            answers[q] = BANK[q]["options"][1]
    total = got = 0
    skills = {}
    for q in qids:
        item = BANK[q]
        w = item["weight"]
        ok = answers.get(q) == item["good"]
        total += w
        got += w * ok
        s = skills.setdefault(item["skill"], [0, 0])
        s[0] += w * ok
        s[1] += w
    score = Rational(100 * got, total)
    return {
        "id": uuid.uuid5(uuid.NAMESPACE_DNS, f"apprenda-{seed}").hex[:8],
        "module": mid,
        "seed": seed,
        "qids": qids,
        "answers": answers,
        "done": True,
        "score": round(float(score), 1),
        "passed": bool(score >= PASS),
        "skills": skills,
        "date": f"{datetime.now():%d/%m/%Y %H:%M}",
    }


DEMO_PROFILES = [
    # (name, [(module, outcome), ...])
    ("Amine", [("py", "pass"), ("data", "partial")]),                        # saved session to resume + locked cf
    ("Salma", [("py", "fail")]),                                              # 1 failed try
    ("Youssef", [("py", "fail_all"), ("py", "fail"), ("py", "fail_all")]),    # exhausted 3 tries, no cert
    ("Lina", [("py", "pass"), ("data", "pass"), ("cf", "fail")]),             # 2 passed + 1 failed cf
    ("Omar", [("py", "fail"), ("py", "pass")]),                               # retry progression
    ("Inès", [("py", "pass"), ("data", "fail")]),                             # 1 passed + 1 failed data
    ("Karim", [("py", "pass"), ("data", "pass")]),                            # ready for cf
    ("Nour", [("py", "pass"), ("data", "pass"), ("cf", "pass")]),             # certified
    ("Mehdi", [("py", "pass"), ("data", "fail")]),                            # 1 passed + 1 failed data
    ("Sara", [("py", "pass"), ("data", "pass"), ("cf", "pass")]),             # certified
]


def _build_demo_users(pwd_hash=None):
    today = datetime.now().strftime("%d/%m/%Y")
    users = {}
    certs = {}
    for i, (name, plan) in enumerate(DEMO_PROFILES):
        uid = f"u{i}"
        tries_seen = {}
        atts = []
        for mid, outcome in plan:
            tries_seen[mid] = n = tries_seen.get(mid, 0) + 1
            atts.append(_make_demo_attempt(uid, mid, n, outcome))
        rec = {
            "name": name,
            "email": f"{name.lower().replace('è', 'e')}@example.com",
            "role": "user",
            "attempts": atts,
            "password": pwd_hash,
        }
        if all(any(a["module"] == m and a["passed"] for a in atts) for m in MODULES):
            cert_id = f"CERT-{uuid.uuid5(uuid.NAMESPACE_DNS, f'apprenda-final-{uid}').hex.upper()}"
            rec["cert"] = cert_id
            rec["cert_date"] = today
            certs[cert_id] = uid
        users[uid] = rec
    return users, certs


def seed_demo():
    if load()["users"]:
        return
    users, certs = _build_demo_users(pwd_hash=None)
    save({"users": users, "certs": certs, "locked": []})


def reseed_demo_learners():
    """Refresh only u0..u9 demo learners while preserving admin and any other users."""
    db = load()
    demo_pwd = hashed("demo1234")
    demo_users, demo_certs = _build_demo_users(pwd_hash=demo_pwd)
    for uid in list(demo_users.keys()):
        old = db["users"].pop(uid, None)
        if old and old.get("cert"):
            db.setdefault("certs", {}).pop(old["cert"], None)
    db["users"].update(demo_users)
    db.setdefault("certs", {}).update(demo_certs)
    save(db)
    return len(demo_users)


def init_app_data():
    """Initialize schema (when PostgreSQL is configured), seed demo data, and ensure admin."""
    database.init_schema(DB)
    seed_demo()
    ensure_accounts()
