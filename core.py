import csv, io, json, os, random, secrets, smtplib, ssl, uuid
from email import message_from_bytes, policy
from cryptography.fernet import Fernet, InvalidToken
from werkzeug.security import check_password_hash, generate_password_hash
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from sympy import Rational
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

DB = Path("data.json")
OUTBOX = Path("outbox")
MAIL_ERRORS = (OSError, ValueError, smtplib.SMTPException, InvalidToken)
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
    if DB.exists():
        return json.loads(DB.read_text("utf-8"))
    return {"users": {}, "certs": {}}

def save(db):
    tmp = DB.with_suffix(".tmp")
    tmp.write_text(json.dumps(db, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(DB)

def add_user(uid, name, email, password=None, role="user"):
    db = load(); email = email.strip().lower()
    if any(u["email"] == email for u in db["users"].values()):
        raise ValueError("Cette adresse e-mail est déjà utilisée.")
    if password is not None and len(password) < 8:
        raise ValueError("Le mot de passe doit contenir au moins 8 caractères.")
    db["users"][uid] = {"name": name.strip(), "email": email, "role": role, "attempts": [],
                        "password": hashed(password) if password else None}
    save(db)

def hashed(password):
    return generate_password_hash(password, method="pbkdf2:sha256")

def login(email, password):
    for uid, u in load()["users"].items():
        if u["email"] == email.strip().lower() and u.get("password"):
            return uid if check_password_hash(u["password"], password) else None

def learners(db):
    return {k: u for k, u in db["users"].items() if u.get("role", "user") == "user"}

def reset_attempts(uid):
    """Redonne des tentatives sur les modules non validés."""
    db = load(); u = db["users"][uid]
    u["attempts"] = [a for a in u["attempts"] if passed(u, a["module"])]
    save(db)

def delete_user(uid):
    db = load()
    if db["users"][uid].get("role") == "admin":
        raise PermissionError("Un administrateur ne peut pas être supprimé ici.")
    db["certs"].pop(db["users"].pop(uid).get("cert"), None)
    save(db)

def ensure_accounts():
    """Crée l'administrateur et complète les comptes de l'ancienne version."""
    db = load()
    for u in db["users"].values():
        u.setdefault("role", "user")
        u["email"] = u["email"].replace("è", "e")
        if not u.get("password"):
            u["password"] = hashed("demo1234")  # comptes fictifs uniquement
    save(db)
    if not any(u.get("role") == "admin" for u in db["users"].values()):
        pwd = os.getenv("ADMIN_PASSWORD") or secrets.token_urlsafe(9)
        add_user("admin", "Administrateur", "admin@example.com", pwd, "admin")
        print(f"\nCompte admin : admin@example.com / {pwd}\nNotez ce mot de passe, il ne sera plus affiché.\n")

def attempts(user, mid):
    return [a for a in user["attempts"] if a["module"] == mid]

def passed(user, mid):
    return any(a["passed"] for a in attempts(user, mid))

def status(user, mid):
    req, tries = MODULES[mid]["requires"], attempts(user, mid)
    if passed(user, mid): return "validé"
    if mid in load().get("locked", []): return "fermé"
    if req and not passed(user, req): return "verrouillé"
    if any(not a["done"] for a in tries): return "en cours"
    return "épuisé" if len(tries) >= MAX_TRIES else "ouvert"

def options(attempt, qid):
    opts = BANK[qid]["options"][:]
    random.Random(f"{attempt['seed']}-{qid}").shuffle(opts)
    return opts

def start(uid, mid, seed=""):
    """Reprend la tentative ouverte, sinon en tire une nouvelle."""
    db = load(); user = db["users"][uid]; state = status(user, mid)
    if state == "en cours":
        return next(a for a in attempts(user, mid) if not a["done"])
    if state != "ouvert":
        raise PermissionError(f"Module {state} : impossible de lancer le quiz.")
    seed = seed or f"{uid}-{mid}-{len(attempts(user, mid)) + 1}"
    ids = [q for q in BANK if q.rstrip("0123456789") == mid]
    a = dict(id=uuid.uuid4().hex[:8], module=mid, seed=seed,
             qids=random.Random(seed).sample(ids, N), answers={},
             done=False, passed=False, score=None, skills={}, date="")
    user["attempts"].append(a); save(db)
    return a

def answer(uid, aid, answers, finish=False):
    db = load(); user = db["users"][uid]
    a = next(a for a in user["attempts"] if a["id"] == aid)
    if a["done"]:
        raise PermissionError("Cette tentative est déjà terminée.")
    if a["module"] in db.get("locked", []):
        raise PermissionError("Ce quiz a été verrouillé par l’administrateur.")
    a["answers"].update({q: v for q, v in answers.items() if q in a["qids"]})
    if finish:
        total, got, skills = 0, 0, {}
        for q in a["qids"]:
            item = BANK[q]; w = item["weight"]
            ok = a["answers"].get(q) == item["good"]
            total += w; got += w * ok
            s = skills.setdefault(item["skill"], [0, 0])
            s[0] += w * ok; s[1] += w
        score = Rational(100 * got, total)  # calcul exact, sans erreur d'arrondi
        a.update(done=True, score=round(float(score), 1), passed=bool(score >= PASS),
                 skills=skills, date=f"{datetime.now():%d/%m/%Y %H:%M}")
    save(db)
    if finish and all(passed(user, m) for m in MODULES):
        certify(uid)
    return a

def feedback(got, total):
    r = got / total
    return "Acquise" if r >= .8 else "À consolider" if r >= .5 else "À revoir"

def certify(uid):
    db = load(); user = db["users"][uid]
    if not all(passed(user, m) for m in MODULES):
        raise PermissionError("Tous les modules doivent être validés.")
    if "cert" not in user:
        user["cert"] = f"CERT-{uuid.uuid4().hex.upper()}"
        db["certs"][user["cert"]] = uid
        save(db)
        send_mail(user)
    return user["cert"]

def set_lock(mid, locked):
    db = load(); closed = set(db.get("locked", []))
    closed.add(mid) if locked else closed.discard(mid)
    db["locked"] = sorted(closed); save(db)

def certify_module(mid):
    """Génère et transmet le certificat à tous ceux qui ont réussi le module."""
    db = load(); new = []
    for u in learners(db).values():
        if passed(u, mid) and mid not in u.setdefault("module_certs", {}):
            u["module_certs"][mid] = f"CERT-{uuid.uuid4().hex.upper()}"
            new.append(u)
    save(db)
    return len(new), sum(send_mail(u, mid) for u in new)

def certificate_pdf(user, mid=None):
    buf = io.BytesIO(); W, H = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(W, H))
    c.setFillColorRGB(.08, .29, .48); c.rect(0, H - 110, W, 110, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1); c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(W / 2, H - 68, "Certificat de réussite")
    c.setFillColorRGB(.1, .1, .15)
    for y, size, text in [(400, 14, "Décerné à"), (355, 34, user["name"]),
                          (300, 14, "pour avoir validé :"),
                          *[(270 - 24 * i, 16, m["title"]) for i, m in enumerate([MODULES[mid]] if mid else MODULES.values())],
                          (90, 11, f"Identifiant unique : {user['module_certs'][mid] if mid else user['cert']}")]:
        c.setFont("Helvetica", size); c.drawCentredString(W / 2, y, text)
    c.save()
    return buf.getvalue()

def _cipher():
    key = DB.with_name("mail.key")
    if not key.exists():
        key.write_bytes(Fernet.generate_key())
    return Fernet(key.read_bytes())

def gmail_address():
    f = DB.with_name("smtp.json")
    return json.loads(f.read_text("utf-8"))["email"] if f.exists() else None

def _smtp(email, password):
    s = smtplib.SMTP("smtp.gmail.com", 587, timeout=15)
    try:
        s.starttls(context=ssl.create_default_context())
        s.login(email, password)
    except Exception:
        s.close()
        raise
    return s

def connect_gmail(email, password):
    """Vérifie la connexion avant d'enregistrer le mot de passe chiffré."""
    email, password = email.strip(), "".join(password.split())
    with _smtp(email, password):
        pass
    DB.with_name("smtp.json").write_text(json.dumps(
        {"email": email, "password": _cipher().encrypt(password.encode()).decode()}), "utf-8")

def disconnect_gmail():
    DB.with_name("smtp.json").unlink(missing_ok=True)

def deliver(msg):
    cfg = json.loads(DB.with_name("smtp.json").read_text("utf-8"))
    del msg["From"]
    msg["From"] = cfg["email"]
    with _smtp(cfg["email"], _cipher().decrypt(cfg["password"].encode()).decode()) as s:
        s.send_message(msg)

def send_mail(user, mid=None):
    """Envoie par Gmail s'il est connecté, sinon met le message en attente dans outbox/."""
    cert = user["module_certs"][mid] if mid else user["cert"]
    msg = EmailMessage()
    msg["From"], msg["To"] = "formation@example.com", user["email"]
    msg["Subject"] = "Votre certificat de réussite"
    msg.set_content(f"Bravo {user['name']} ! Votre certificat est joint.")
    msg.add_attachment(certificate_pdf(user, mid), maintype="application",
                       subtype="pdf", filename="certificat.pdf")
    if gmail_address():
        try:
            deliver(msg)
            return True
        except MAIL_ERRORS as e:
            print("Envoi impossible, message en attente :", e)
    OUTBOX.mkdir(exist_ok=True)
    (OUTBOX / f"{cert}.eml").write_bytes(bytes(msg))
    return False

def send_pending():
    sent = failed = 0
    for f in OUTBOX.glob("*.eml"):
        msg = message_from_bytes(f.read_bytes(), policy=policy.default)
        if msg["To"].endswith("@example.com"):
            continue  # comptes fictifs
        try:
            deliver(msg); f.unlink(); sent += 1
        except MAIL_ERRORS:
            failed += 1
    return sent, failed

def report_csv(user):
    out = io.StringIO(); w = csv.writer(out, delimiter=";")
    w.writerow(["Apprenant", "Module", "Tentative", "Date", "Graine", "Score", "Validé", "Compétences", "Réponses", "Certificat"])
    seen = {}
    for a in user["attempts"]:
        seen[a["module"]] = n = seen.get(a["module"], 0) + 1
        skills = ", ".join(f"{k}: {feedback(*v)}" for k, v in a["skills"].items())
        replies = " / ".join(f"{BANK[q]['text']} → {a['answers'].get(q, '-')}" for q in a["qids"])
        w.writerow([user["name"], MODULES[a["module"]]["title"], n, a["date"], a["seed"],
                    a["score"], "oui" if a["passed"] else "non", skills, replies, user.get("cert", "")])
    return out.getvalue().encode("utf-8-sig")

def seed_demo():
    if load()["users"]: return
    names = "Amine Salma Youssef Lina Omar Inès Karim Nour Mehdi Sara".split()
    for i, name in enumerate(names):
        uid = f"u{i}"; add_user(uid, name, f"{name.lower().replace('è', 'e')}@example.com")
        rng = random.Random(i)
        for mid in list(MODULES)[: i % 4]:
            a = start(uid, mid)
            rate = .55 + .05 * i
            replies = {q: BANK[q]["good"] if rng.random() < rate else BANK[q]["options"][1] for q in a["qids"]}
            answer(uid, a["id"], replies, finish=True)
