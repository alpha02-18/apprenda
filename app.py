import os, secrets
from pathlib import Path
from flask import Flask, Response, abort, g, redirect, render_template_string, request, session, url_for
import core
import learning
import home

app = Flask(__name__)
key = Path("secret.key")
if not key.exists():
    key.write_text(secrets.token_hex(32))
app.secret_key = os.getenv("SECRET_KEY") or key.read_text()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
CSRF = '<input type="hidden" name="csrf" value="{{session.csrf}}">'

from design import HEAD, PAGE

AUTH = HEAD + """<main style="max-width:400px;margin:8vh auto"><div class="hero"><h1>✦ Apprendo</h1>{{'Créez votre compte' if register else 'Connectez-vous'}}</div>
{% if error %}<p class="card" role="alert">{{error}}</p>{% endif %}<form method="post" class="card" style="margin-top:14px">""" + CSRF + """
{% if register %}<label>Nom<br><input name="name" required></label>{% endif %}<label>E-mail<br><input name="email" type="email" required></label>
<label>Mot de passe<br><input name="password" type="password" minlength="8" required></label><p><button>{{'Créer le compte' if register else 'Se connecter'}}</button></form>
<p><a href="{{'/login' if register else '/register'}}">{{'J’ai déjà un compte' if register else 'Créer un compte'}}</a></p></main>"""

ADMIN = HEAD + """<main style="max-width:1000px;margin:auto"><div class="hero"><h1>Administration</h1>{{users|length}} apprenants</div>
<p><a class="btn" href="/admin/gmail">Connexion Gmail</a></p>

{% if error %}<p class="card" role="alert">{{error}}</p>{% endif %}
{% if message %}<p class="card" role="status">{{message}}</p>{% endif %}
<h2>Quiz et certificats</h2><div class="grid">{% for m,info in modules.items() %}<div class="card"><span class="tag">{{'verrouillé' if m in locked else 'ouvert'}}</span><h3>{{info.title}}</h3>
{% for action,label in [('open','Ouvrir') if m in locked else ('lock','Verrouiller'), ('certify','Générer et envoyer les certificats')] %}<form method="post" action="/admin/module/{{m}}/{{action}}">""" + CSRF + """<p><button>{{label}}</button></form>{% endfor %}</div>{% endfor %}</div>
<h2>Apprenants</h2><div class="card" style="overflow-x:auto"><table><tr><th>Nom<th>Modules validés<th>Tentatives<th>Actions</tr>
{% for k,u in users.items() %}<tr><td><a href="/u/{{k}}"><b>{{u.name}}</b></a><br><small>{{u.email}}</small>
<td>{% for m in modules %}{% if passed(u,m) %}<span class="tag">{{modules[m].title}}</span> {% endif %}{% endfor %}<td>{{u.attempts|length}}
<td><a class="btn alt" href="/u/{{k}}/bilan.csv">Bilan CSV</a>{% if u.cert %} <a class="btn alt" href="/u/{{k}}/certificat.pdf">Certificat</a>{% endif %}
{% for action,label in [('reset','Redonner des tentatives'),('delete','Supprimer')] %}<form method="post" action="/admin/{{k}}/{{action}}" style="display:inline">""" + CSRF + """
{% if action=='delete' %}<label style="display:inline"><input type="checkbox" required> Confirmer</label>{% endif %}<button>{{label}}</button></form>{% endfor %}</tr>{% endfor %}</table></div>
<h2>Nouveau compte</h2><form method="post" class="card">""" + CSRF + """<input name="name" placeholder="Nom" required> <input name="email" type="email" placeholder="E-mail" required>
<input name="password" type="password" minlength="8" placeholder="Mot de passe" required> <select name="role"><option value="user">Apprenant</option><option value="admin">Administrateur</option></select> <button>Créer le compte</button></form></main>"""

GMAIL = HEAD + """<main style="max-width:520px;margin:auto"><div class="hero"><h1>Connexion Gmail</h1>{{'Connecté : ' ~ address if address else 'Aucun compte connecté'}}</div>
<p><a href="/admin">Retour à l’administration</a></p>{% if message %}<p class="card" role="status">{{message}}</p>{% endif %}
<form method="post" class="card">""" + CSRF + """<label>Adresse Gmail<br><input type="email" name="email" value="{{address or ''}}" required></label>
<label>Mot de passe d’application (16 caractères)<br><input type="password" name="password" autocomplete="off" required></label>
<p><button name="action" value="connect">Tester et connecter</button></form>
<p class="card">Activez la validation en deux étapes sur votre compte Google, puis créez un mot de passe d’application sur <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener"><u>myaccount.google.com/apppasswords</u></a>.</p>
{% if address %}<form method="post">""" + CSRF + """<button name="action" value="pending">Envoyer les e-mails en attente</button> <button class="alt" name="action" value="disconnect">Déconnecter</button></form>{% endif %}</main>"""

@app.route("/admin/gmail", methods=["GET", "POST"])
def gmail():
    message = None
    if request.method == "POST":
        action = request.form.get("action")
        if action == "connect":
            try:
                core.connect_gmail(request.form["email"], request.form["password"])
                message = "Gmail est connecté."
            except core.MAIL_ERRORS:
                message = "Connexion refusée. Vérifiez l’adresse, le mot de passe d’application et Internet."
        elif action == "pending":
            sent, failed = core.send_pending()
            message = f"{sent} e-mails envoyés, {failed} échecs."
        elif action == "disconnect":
            core.disconnect_gmail()
            message = "Gmail est déconnecté."
    return render_template_string(GMAIL, address=core.gmail_address(), message=message)

@app.before_request
def guard():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and not secrets.compare_digest(request.form.get("csrf", "").encode(), session["csrf"].encode()):
        abort(400)
    g.me = core.load()["users"].get(session.get("uid"))
    if request.endpoint in ("signin", "register", "home", "static"):
        return
    if not g.me:
        return redirect(url_for("signin"))
    uid = (request.view_args or {}).get("uid")
    admin = g.me["role"] == "admin"
    if request.path.startswith("/admin") and not admin:
        abort(403)
    if uid and uid != session["uid"] and not admin:
        abort(403)
    if admin and request.endpoint in ("begin", "quiz"):
        abort(403)

def open_session(uid):
    session.clear()
    session["uid"] = uid
    return redirect("/app")

@app.route("/login", methods=["GET", "POST"])
def signin():
    error = None
    if request.method == "POST":
        uid = core.login(request.form["email"], request.form["password"])
        if uid:
            return open_session(uid)
        error = "E-mail ou mot de passe incorrect."
    return render_template_string(AUTH, register=False, error=error)

@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        uid, f = core.uuid.uuid4().hex, request.form
        try:
            core.add_user(uid, f["name"], f["email"], f["password"])
            return open_session(uid)
        except ValueError as e:
            error = str(e)
    return render_template_string(AUTH, register=True, error=error)

@app.post("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/admin", methods=["GET", "POST"])
def admin():
    error = None
    if request.method == "POST":
        f = request.form
        try:
            role = "admin" if f["role"] == "admin" else "user"
            core.add_user(core.uuid.uuid4().hex, f["name"], f["email"], f["password"], role)
        except ValueError as e:
            error = str(e)
    return render_template_string(ADMIN, users=core.learners(core.load()), modules=core.MODULES,
                                  passed=core.passed, error=error,
                                  locked=core.load().get("locked", []), message=session.pop("message", None))

@app.post("/admin/module/<mid>/<action>")
def manage_module(mid, action):
    if mid not in core.MODULES or action not in ("open", "lock", "certify"):
        abort(404)
    if action == "certify":
        total, sent = core.certify_module(mid)
        session["message"] = f"{total} nouveaux certificats : {sent} envoyés par e-mail, {total - sent} enregistrés dans outbox/."
    else:
        core.set_lock(mid, action == "lock")
    return redirect("/admin")

@app.get("/u/<uid>/certificat/<mid>.pdf")
def module_certificate(uid, mid):
    user = get_user(uid)
    if mid not in user.get("module_certs", {}): abort(404)
    return download(core.certificate_pdf(user, mid), "application/pdf", f"certificat-{mid}.pdf")

@app.post("/admin/<uid>/<action>")
def manage(uid, action):
    if uid not in core.learners(core.load()) or action not in ("reset", "delete"):
        abort(404)
    (core.reset_attempts if action == "reset" else core.delete_user)(uid)
    return redirect("/admin")

def get_user(uid):
    return core.load()["users"].get(uid) or abort(404)

def view(uid, quiz=None, error=None):
    users = core.learners(core.load()); user = users.get(uid) or abort(404)
    done = [a for a in user["attempts"] if a["done"]]
    scores = [a["score"] for u in users.values() for a in u["attempts"] if a["done"]]
    return render_template_string(PAGE, uid=uid, user=user, users=users, quiz=quiz, error=error, done=done,
        modules=core.MODULES, bank=core.BANK, options=core.options, status=core.status,
        attempts=core.attempts, passed=core.passed, feedback=core.feedback, PASS=core.PASS, MAX=core.MAX_TRIES,
        progress=round(100 * sum(core.passed(user, m) for m in core.MODULES) / len(core.MODULES)),
        average=round(sum(scores) / len(scores), 1) if scores else 0,
        certified=sum("cert" in u for u in users.values()))

@app.get("/app")
def dashboard_home():
    if g.me["role"] == "admin":
        return redirect("/admin")
    return redirect(url_for("dashboard", uid=session["uid"]))

@app.get("/u/<uid>")
def dashboard(uid):
    return view(uid)

@app.post("/u/<uid>/start/<mid>")
def begin(uid, mid):
    get_user(uid)
    if mid not in core.MODULES: abort(404)
    try:
        a = core.start(uid, mid, request.form.get("seed", "").strip())
    except PermissionError as e:
        return view(uid, error=str(e)), 403
    return redirect(url_for("quiz", uid=uid, aid=a["id"]))

@app.route("/u/<uid>/quiz/<aid>", methods=["GET", "POST"])
def quiz(uid, aid):
    a = next((a for a in get_user(uid)["attempts"] if a["id"] == aid), None) or abort(404)
    if a["done"]:
        return redirect(url_for("dashboard", uid=uid))
    if core.status(get_user(uid), a["module"]) == "fermé":
        return view(uid, error="Ce quiz est verrouillé par l’administrateur."), 403
    if request.method == "POST":
        replies = {k: v for k, v in request.form.items() if k != "action"}
        core.answer(uid, aid, replies, request.form["action"] == "finish")
        if request.form["action"] == "finish":
            return redirect(f"/u/{uid}/review/{aid}")
        return redirect(url_for("dashboard", uid=uid))
    return view(uid, quiz=a)

def download(data, mime, name):
    return Response(data, mimetype=mime, headers={"Content-Disposition": f"attachment; filename={name}"})

@app.get("/u/<uid>/bilan.csv")
def report(uid):
    return download(core.report_csv(get_user(uid)), "text/csv", f"bilan-{uid}.csv")

@app.get("/u/<uid>/certificat.pdf")
def certificate(uid):
    user = get_user(uid)
    if "cert" not in user: abort(403)
    return download(core.certificate_pdf(user), "application/pdf", "certificat.pdf")

learning.register(app, HEAD, get_user)
home.register(app)

if __name__ == "__main__":
    core.seed_demo()
    core.ensure_accounts()
    app.run(threaded=False)
