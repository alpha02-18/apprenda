import os, secrets
from pathlib import Path
from flask import Flask, Response, abort, g, redirect, render_template_string, request, session, url_for
import core
import learning

app = Flask(__name__)
key = Path("secret.key")
if not key.exists():
    key.write_text(secrets.token_hex(32))
app.secret_key = os.getenv("SECRET_KEY") or key.read_text()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
CSRF = '<input type="hidden" name="csrf" value="{{session.csrf}}">'

PAGE = """<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Apprendo</title>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700&display=swap" rel="stylesheet">
<style>
:root{--v:#6e63e5;--soft:#eeecfc;--bg:#f6f6fc;--ink:#17152b;--mute:#8b89a0}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px 'Plus Jakarta Sans',sans-serif}
a{color:inherit;text-decoration:none}.app{display:grid;grid-template-columns:220px 1fr 290px;min-height:100vh}
nav,aside{background:#fff;padding:26px 20px}nav a{display:block;padding:9px 10px;border-radius:10px}
nav a.on,nav a:hover{background:var(--soft);color:var(--v);font-weight:600}
main{padding:26px;min-width:0}h2{font-size:17px;margin:26px 0 12px}small{color:var(--mute)}
.hero{background:var(--v);color:#fff;border-radius:18px;padding:28px;position:relative;overflow:hidden}
.hero h1{margin:0 0 16px;font-size:27px;max-width:420px}.hero:after{content:"✦";position:absolute;right:40px;top:-30px;font-size:180px;opacity:.25}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}
.card{background:#fff;border-radius:16px;padding:16px}
.tag{display:inline-block;background:var(--soft);color:var(--v);border-radius:20px;padding:3px 10px;font-size:12px}
button,.btn{border:0;border-radius:24px;background:var(--ink);color:#fff;padding:10px 18px;font:600 13px inherit;cursor:pointer;display:inline-block}
.alt{background:var(--soft);color:var(--v)}input,select{padding:9px;border:1px solid #ddd;border-radius:10px;font:inherit;max-width:100%}
.ring{width:130px;height:130px;border-radius:50%;margin:12px auto;display:grid;place-items:center;background:conic-gradient(var(--v) calc(var(--p)*1%),var(--soft) 0)}
.ring b{background:#fff;width:112px;height:112px;border-radius:50%;display:grid;place-items:center;font-size:26px}
.bars{display:flex;align-items:flex-end;gap:8px;height:120px}.bars i{flex:1;background:var(--v);border-radius:6px 6px 0 0}.bars i.ko{background:#d5d1f7}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:8px;border-bottom:1px solid #eee}
fieldset{border:0;background:#fff;border-radius:16px;margin:0 0 12px;padding:16px}label{display:block;padding:5px}
:focus-visible{outline:3px solid #f0a020}@media(max-width:950px){.app{grid-template-columns:1fr}}

body{background:radial-gradient(circle at 80% 0,#ece9ff,transparent 45%),var(--bg);line-height:1.6}
nav,aside{box-shadow:0 0 30px #6e63e512}.hero{background:linear-gradient(120deg,#5b4fd9,#8b6cf0 60%,#c073d8);box-shadow:0 14px 30px #6e63e540}
.card,fieldset{border:1px solid #e9e7f8;box-shadow:0 6px 18px #2a1f7a0d}
.grid>.card{border-top:5px solid var(--v);transition:transform .2s}.grid>.card:nth-child(2){border-top-color:#d65aa8}.grid>.card:nth-child(3){border-top-color:#2a9fd0}
.grid>.card:hover{transform:translateY(-4px)}button,.btn{transition:filter .2s}button:hover,.btn:hover{filter:brightness(1.3)}
label:has(input[type=radio]){border:2px solid var(--soft);border-radius:12px;padding:10px 14px;margin:8px 0;cursor:pointer}
label:has(input:checked){border-color:var(--v);background:var(--soft)}
pre{background:#1d1a38;color:#e8e6ff;padding:14px;border-radius:12px;overflow-x:auto}summary{cursor:pointer;color:var(--v);font-weight:600}
.meter{height:9px;background:var(--soft);border-radius:9px;overflow:hidden;margin-bottom:12px}.meter i{display:block;height:100%;background:linear-gradient(90deg,var(--v),#c073d8)}
.card.good{border-left:6px solid #23a36b}.card.bad{border-left:6px solid #e0803a}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style><div class="app">
<nav><h2 style="margin-top:0">✦ Apprendo</h2><p><b>{{g.me.name}}</b><br><small>{{g.me.email}}</small></p>
{% if g.me.role=='admin' %}<a href="/admin">Administration</a><a class="on">Fiche de {{user.name}}</a>{% else %}<a class="on" href="/">Tableau de bord</a>{% endif %}
<form method="post" action="/logout">__CSRF__<p><button class="alt">Se déconnecter</button></form></nav>
<main>{% if quiz %}
 <h1>{{modules[quiz.module].title}}</h1><small>Graine : {{quiz.seed}}</small>
 <form method="post" style="margin-top:16px">__CSRF__{% for q in quiz.qids %}<fieldset><b>{{bank[q].text}}</b>
  <span class="tag">{{bank[q].skill}}, poids {{bank[q].weight}}</span>
  {% for o in options(quiz,q) %}<label><input type="radio" name="{{q}}" value="{{o}}" {{'checked' if quiz.answers.get(q)==o}}> {{o}}</label>{% endfor %}</fieldset>{% endfor %}
  <button class="alt" name="action" value="save">Sauvegarder et quitter</button> <button name="action" value="finish">Terminer le quiz</button></form>
{% else %}
 <div class="hero"><h1>Progressez module après module, {{user.name}}</h1>Seuil de réussite : {{PASS}} %, {{MAX}} tentatives par module.</div>
 {% if error %}<p class="card" role="alert">{{error}}</p>{% endif %}
 <h2>Vos modules</h2><div class="grid">{% for m,info in modules.items() %}{% set s=status(user,m) %}
  <div class="card"><span class="tag">{{s}}</span><h3>{{info.title}}</h3><small>{{attempts(user,m)|length}}/{{MAX}} tentatives{% if info.requires %}<br>Prérequis : {{modules[info.requires].title}}{% endif %}</small>
  {% if g.me.role=='admin' or not info.requires or passed(user,info.requires) %}<p><a class="tag" href="/u/{{uid}}/lesson/{{m}}">📘 Lire le cours</a></p>{% endif %}
  {% if s in ['ouvert','en cours'] and g.me.role!='admin' %}<form method="post" action="{{url_for('begin',uid=uid,mid=m)}}">__CSRF__
   {% if s=='ouvert' %}<p><input name="seed" placeholder="Graine (facultative)">{% endif %}<p><button>{{'Reprendre' if s=='en cours' else 'Commencer'}}</button></form>{% endif %}</div>{% endfor %}</div>
 <h2>Ma maîtrise</h2><div class="card">{% set sk={} %}{% for a in done %}{% set _=sk.update(a.skills) %}{% endfor %}
{% for k,v in sk.items() %}{% set pct=(100*v[0]/v[1])|round|int %}<b>{{k}}</b> <small>{{pct}} % · {{feedback(*v)}}</small><div class="meter"><i style="width:{{pct}}%"></i></div>
{% else %}Lisez un cours puis passez un quiz pour voir vos compétences progresser.{% endfor %}</div>
 <h2>Résultats et compétences</h2><div class="card" style="overflow-x:auto"><table><tr><th>Module<th>Score<th>Retour par compétence</tr>
 {% for a in done|reverse %}<tr><td>{{modules[a.module].title}}<br><small>{{a.date}}</small><br><a class="tag" href="/u/{{uid}}/review/{{a.id}}">Voir la correction</a><td>{{a.score}} %<td>{% for k,v in a.skills.items() %}<span class="tag">{{k}} : {{feedback(*v)}}</span> {% endfor %}</tr>
 {% else %}<tr><td colspan="3">Aucun résultat. Commencez le premier module.</tr>{% endfor %}</table></div>
{% endif %}</main>
<aside><h2 style="margin-top:0">Statistiques</h2><div class="ring" style="--p:{{progress}}"><b>{{progress}}%</b></div>
<p style="text-align:center"><small>Modules validés</small></p>
<h2>Scores par tentative</h2><div class="card bars" style="background:var(--bg)">{% for a in done %}<i class="{{'' if a.passed else 'ko'}}" style="height:{{a.score}}%" title="{{a.score}} %"></i>{% endfor %}</div>
<h2>Groupe</h2><p>Score moyen : {{average}} %<br>Certifiés : {{certified}}/{{users|length}}</p>
<h2>Exports</h2><p><a class="btn alt" href="{{url_for('report',uid=uid)}}">Exporter le bilan CSV</a></p>
{% for m in user.module_certs or {} %}<p><a class="btn alt" href="/u/{{uid}}/certificat/{{m}}.pdf">Certificat : {{modules[m].title}}</a></p>{% endfor %}
{% if user.cert %}<p><a class="btn" href="{{url_for('certificate',uid=uid)}}">Télécharger le certificat</a></p>{% else %}<small>Le certificat apparaît après validation des trois modules.</small>{% endif %}</aside></div></html>"""

HEAD = PAGE[:PAGE.index('<div class="app">')]
PAGE = PAGE.replace("__CSRF__", CSRF)

AUTH = HEAD + """<main style="max-width:400px;margin:8vh auto"><div class="hero"><h1>✦ Apprendo</h1>{{'Créez votre compte' if register else 'Connectez-vous'}}</div>
{% if error %}<p class="card" role="alert">{{error}}</p>{% endif %}<form method="post" class="card" style="margin-top:14px">""" + CSRF + """
{% if register %}<label>Nom<br><input name="name" required></label>{% endif %}<label>E-mail<br><input name="email" type="email" required></label>
<label>Mot de passe<br><input name="password" type="password" minlength="8" required></label><p><button>{{'Créer le compte' if register else 'Se connecter'}}</button></form>
<p><a href="{{'/login' if register else '/register'}}">{{'J’ai déjà un compte' if register else 'Créer un compte'}}</a></p></main>"""

ADMIN = HEAD + """<main style="max-width:1000px;margin:auto"><div class="hero"><h1>Administration</h1>{{users|length}} apprenants</div>
<p><a class="btn" href="/admin/gmail">Connexion Gmail</a></p>
<form method="post" action="/logout">""" + CSRF + """<p><button class="alt">Se déconnecter</button></form>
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
    if request.endpoint in ("signin", "register"):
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
    return redirect("/")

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

@app.get("/")
def home():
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

if __name__ == "__main__":
    core.seed_demo()
    core.ensure_accounts()
    app.run(threaded=False)