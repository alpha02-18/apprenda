"""Web routes, access control (CSRF/RBAC), error handlers, and page views."""
import secrets
import uuid
from flask import Response, abort, g, redirect, render_template_string, request, session, url_for
from apprenda import core, database, symbolic, verification
from apprenda.web.design import (
    BRAND_LOGO_SVG,
    CSRF,
    FOOT,
    HEAD,
    PAGE,
    build_cert_context,
    build_module_cards,
)

AUTH = HEAD + """<main class="page-main page-auth">
  <div class="auth-card">
    <div class="auth-header">
      <div style="display:flex;justify-content:center">""" + BRAND_LOGO_SVG + """</div>
      <h1>{{'Créer un compte' if register else 'Connexion'}}</h1>
      <p>{{'Rejoignez la plateforme de formation Python ENSET Mohammedia.' if register else 'Accédez à vos cours, quiz et certificats officiels.'}}</p>
    </div>
    {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
    <form method="post">""" + CSRF + """
      {% if register %}
      <div class="field">
        <label for="auth-name">Nom complet</label>
        <input class="input" id="auth-name" name="name" autocomplete="name" placeholder="Ex. Mohamed Amine" required>
      </div>
      {% endif %}
      <div class="field">
        <label for="auth-email">Adresse e-mail</label>
        <input class="input" id="auth-email" name="email" type="email" autocomplete="{{'email' if register else 'username'}}" placeholder="nom@exemple.com" required>
      </div>
      <div class="field">
        <label for="auth-password">Mot de passe</label>
        <input class="input" id="auth-password" name="password" type="password" minlength="8" autocomplete="{{'new-password' if register else 'current-password'}}" placeholder="Minimum 8 caractères" required>
      </div>
      {% if not register %}<p style="text-align:right;margin:0 0 8px"><a href="/forgot">Mot de passe oublié ?</a></p>{% endif %}
      <button type="submit" class="btn btn-lg btn-block" style="margin-top:6px">{{'Créer mon compte' if register else 'Se connecter'}}</button>
    </form>
    <p class="auth-switch">
      {% if register %}Déjà inscrit ? <a href="/login">Se connecter</a>{% else %}Nouveau ici ? <a href="/register">Créer un compte</a>{% endif %}
    </p>
  </div>
</main>""" + FOOT

CONFIRM = HEAD + """<main class="page-main page-auth">
  <div class="auth-card">
    <div class="auth-header">
      <h1>Vérifiez votre e-mail</h1>
      <p>Saisissez le code à 6 chiffres reçu par e-mail (pensez au dossier spam).</p>
    </div>
    {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
    <form method="post">""" + CSRF + """
      <div class="field">
        <label for="auth-code">Code de vérification</label>
        <input class="input" id="auth-code" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required>
      </div>
      <button type="submit" class="btn btn-lg btn-block">Confirmer</button>
    </form>
    <p class="auth-switch"><a href="/register">Recommencer l'inscription</a></p>
  </div>
</main>""" + FOOT

FORGOT = HEAD + """<main class="page-main page-auth">
  <div class="auth-card">
    <div class="auth-header">
      <h1>Mot de passe oublié</h1>
      <p>{{'Si un compte existe pour cette adresse, un code a été envoyé (pensez aux spams).' if step == 2 else 'Saisissez votre adresse e-mail pour recevoir un code.'}}</p>
    </div>
    {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
    <form method="post" action="{{'/reset' if step == 2 else '/forgot'}}">""" + CSRF + """
      {% if step == 2 %}
      <div class="field">
        <label for="reset-code">Code reçu</label>
        <input class="input" id="reset-code" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required>
      </div>
      <div class="field">
        <label for="reset-password">Nouveau mot de passe</label>
        <input class="input" id="reset-password" name="password" type="password" minlength="8" autocomplete="new-password" required>
      </div>
      {% else %}
      <div class="field">
        <label for="forgot-email">Adresse e-mail</label>
        <input class="input" id="forgot-email" name="email" type="email" required>
      </div>
      {% endif %}
      <button type="submit" class="btn btn-lg btn-block">{{'Changer le mot de passe' if step == 2 else 'Recevoir le code'}}</button>
    </form>
    <p class="auth-switch"><a href="/login">Retour à la connexion</a>{% if step == 2 %} • <a href="/forgot">Demander un nouveau code</a>{% endif %}</p>
  </div>
</main>""" + FOOT

ADMIN = HEAD + """<main class="page-main page-admin">
  <div class="page-hero" style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:14px">
    <div>
      <span class="badge badge-bases">Administration</span>
      <h1>Tableau de bord administrateur</h1>
      <p>Suivi des résultats, gestion des évaluations, attestations et comptes apprenants.</p>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:8px">
      <a class="btn btn-alt" href="/admin/bilan-global.csv">Exporter le bilan global</a>
      <a class="btn" href="/admin/gmail">Messagerie ({{'Activée' if gmail_connected else 'À configurer'}})</a>
    </div>
  </div>

  {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
  {% if message %}<div class="alert alert-ok" role="status"><span>{{message}}</span></div>{% endif %}

  <div class="admin-stats">
    <div class="stat-card"><small>Apprenants</small><strong>{{stats.total_learners}}</strong></div>
    <div class="stat-card"><small>Taux de réussite</small><strong>{{stats.pass_rate}} %</strong></div>
    <div class="stat-card"><small>Score moyen</small><strong>{{stats.avg_score}} %</strong></div>
    <div class="stat-card"><small>Certificats finaux</small><strong>{{stats.certified_count}}</strong></div>
    <div class="stat-card"><small>E-mails en attente</small><strong>{{outbox_count}}</strong></div>
  </div>

  <section class="section-block" style="margin-top:0">
    <div class="section-heading">
      <h2>Analyse des performances</h2>
      <p>Suivi agrégé par module et maîtrise des compétences sur l'ensemble de la cohorte</p>
    </div>
    <div class="two-col">
      <div class="panel-card">
        <h3>Performance par module</h3>
        {% for ms in stats.by_module %}
        <div class="skill-row">
          <div class="skill-head">
            <strong>{{ms.title}}</strong>
            <small>{{ms.passed_users}}/{{stats.total_learners}} validés ({{ms.pass_rate}} %) · moy. {{ms.avg_score}} % · {{ms.attempts}} tentatives</small>
          </div>
          <div class="meter"><i style="width:{{ms.pass_rate}}%"></i></div>
        </div>
        {% endfor %}
      </div>

      <div class="panel-card">
        <h3>Maîtrise par compétence</h3>
        {% for sk in stats.by_skill %}
        <div class="skill-row">
          <div class="skill-head">
            <strong>{{sk.name}} <span class="badge {{'badge-ok' if sk.label == 'Acquise' else 'badge-warn' if sk.label == 'À consolider' else 'badge-err'}}" style="margin-left:6px">{{sk.label}}</span></strong>
            <small>{{sk.got}}/{{sk.total}} pts · {{sk.pct}} %</small>
          </div>
          <div class="meter"><i style="width:{{sk.pct}}%"></i></div>
        </div>
        {% else %}
        <p style="margin:0;color:var(--mute)">Aucune tentative terminée pour le moment.</p>
        {% endfor %}
      </div>
    </div>
  </section>

  <section class="section-block">
    <div class="section-heading">
      <h2>Quiz et certificats</h2>
      <p>Verrouillez ou ouvrez l'accès à chaque module et délivrez les attestations</p>
    </div>
    <div class="modules-grid">
      {% for m, info in modules.items() %}
      <div class="module-card">
        <div class="module-head">
          <h3 class="module-title">{{info.title}}</h3>
          <span class="badge {{'badge-err' if m in locked else 'badge-ok'}}">{{'Verrouillé' if m in locked else 'Ouvert'}}</span>
        </div>
        <div class="module-actions" style="border-top:0;padding-top:6px;margin-top:auto">
          <form method="post" action="/admin/module/{{m}}/{{'open' if m in locked else 'lock'}}">""" + CSRF + """
            <button type="submit" class="btn btn-alt btn-sm">{{'Ouvrir le quiz' if m in locked else 'Verrouiller'}}</button>
          </form>
          <form method="post" action="/admin/module/{{m}}/certify">""" + CSRF + """
            <button type="submit" class="btn btn-sm">Générer et envoyer</button>
          </form>
        </div>
      </div>
      {% endfor %}
    </div>
  </section>

  <section class="section-block">
    <div class="section-heading">
      <h2>Apprenants</h2>
      <p>Progression individuelle, moyennes, certificats et exports</p>
    </div>
    <div class="panel-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Apprenant</th><th>Progression</th><th>Moyenne</th><th>Tentatives</th><th>Certificats</th><th>Actions</th></tr>
          </thead>
          <tbody>
            {% for k, u in users.items() %}
            {% set ls = stats.learner_stats[k] %}
            <tr>
              <td><a href="/u/{{k}}" style="color:var(--brand-text);font-weight:600">{{u.name}}</a><br><small style="color:var(--mute)">{{u.email}}</small></td>
              <td style="min-width:130px">
                <div class="meter-row" style="margin:0"><div class="meter"><i style="width:{{ls.progress_pct}}%"></i></div><span class="meter-pct">{{ls.progress_pct}}%</span></div>
              </td>
              <td>{% if ls.avg_score is not none %}<span class="badge {{'badge-ok' if ls.avg_score >= 70 else 'badge-warn'}}">{{ls.avg_score}} %</span>{% else %}<small style="color:var(--mute)">—</small>{% endif %}</td>
              <td>{{u.attempts|length}}</td>
              <td>
                {% if u.cert %}<a class="badge badge-ok" href="/u/{{k}}/certificat.pdf" style="margin:2px">Certificat final</a>{% endif %}
                {% for m in (u.module_certs or {}) %}<a class="badge badge-neutral" href="/u/{{k}}/certificat/{{m}}.pdf" style="margin:2px">{{modules[m].title}}</a>{% endfor %}
              </td>
              <td>
                <div class="actions-cell">
                  <a class="btn btn-alt btn-sm" href="/u/{{k}}/bilan.csv" title="Télécharger le relevé tableur">Relevé</a>
                  <a class="btn btn-alt btn-sm" href="/u/{{k}}/bilan.json" title="Télécharger le bilan détaillé">Détail</a>
                  <form method="post" action="/admin/{{k}}/reset">""" + CSRF + """<button type="submit" class="btn btn-alt btn-sm">Réinitialiser</button></form>
                  <form method="post" action="/admin/{{k}}/delete" style="display:inline-flex;align-items:center;gap:6px">""" + CSRF + """
                    <label class="confirm-check"><input type="checkbox" required> Confirmer</label>
                    <button type="submit" class="btn btn-danger-outline btn-sm">Supprimer</button>
                  </form>
                </div>
              </td>
            </tr>
            {% else %}
            <tr><td colspan="6" style="color:var(--mute)">Aucun apprenant enregistré.</td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <section class="section-block">
    <div class="section-heading">
      <h2>Nouveau compte</h2>
      <p>Créez un compte apprenant ou administrateur</p>
    </div>
    <div class="panel-card">
      <form method="post" class="inline-form-grid">""" + CSRF + """
        <div class="field" style="margin:0"><label for="new-name">Nom</label><input class="input" id="new-name" name="name" placeholder="Nom complet" required></div>
        <div class="field" style="margin:0"><label for="new-email">E-mail</label><input class="input" id="new-email" name="email" type="email" placeholder="nom@exemple.com" required></div>
        <div class="field" style="margin:0"><label for="new-pwd">Mot de passe</label><input class="input" id="new-pwd" name="password" type="password" minlength="8" placeholder="8 caractères min." required></div>
        <div class="field" style="margin:0"><label for="new-role">Rôle</label><select class="input" id="new-role" name="role"><option value="user">Apprenant</option><option value="admin">Administrateur</option></select></div>
        <button type="submit" class="btn" style="height:40px">Créer le compte</button>
      </form>
    </div>
  </section>

  {% if admins %}
  <section class="section-block">
    <div class="section-heading"><h2>Comptes administrateurs</h2></div>
    <div class="panel-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Nom</th><th>E-mail</th></tr></thead>
          <tbody>
            {% for k, u in admins.items() %}
            <tr><td><strong>{{u.name}}</strong></td><td>{{u.email}}</td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>
  </section>
  {% endif %}
</main>""" + FOOT

GMAIL = HEAD + """<main class="page-main page-narrow" style="max-width:740px">
  <a class="back-link" href="/admin">← Retour à l'administration</a>
  <div class="page-hero">
    <span class="badge {{'badge-ok' if address else 'badge-warn'}}">{{'Messagerie active' if address else 'Non configurée'}}</span>
    <h1>Messagerie et envoi des certificats</h1>
    <p>{{'Adresse d’envoi active : ' ~ address if address else 'Connectez votre adresse d’envoi Google pour transmettre automatiquement les certificats aux apprenants.'}}</p>
  </div>
  {% if message %}<div class="alert {{'alert-ok' if ('connectée' in message and 'déconnectée' not in message) or 'envoyé' in message else 'alert-err' if 'impossible' in message or 'Échec' in message else ''}}" role="status"><span>{{message}}</span></div>{% endif %}
  <div class="panel-card" style="margin-bottom:16px">
    <h3>Configurer l'adresse d'envoi</h3>
    <form method="post">""" + CSRF + """
      <div class="field">
        <label for="gmail-email">Adresse e-mail Google</label>
        <input class="input" id="gmail-email" type="email" name="email" value="{{address or ''}}" required>
      </div>
      <div class="field">
        <label for="gmail-pwd">Mot de passe d’application (16 caractères)</label>
        <input class="input" id="gmail-pwd" type="password" name="password" autocomplete="off" required>
      </div>
      <button type="submit" class="btn" name="action" value="connect">Vérifier et connecter</button>
    </form>
  </div>
  <div class="panel-card" style="margin-bottom:16px;font-size:13.5px;color:var(--ink-2)">
    <p style="margin:0">Pour connecter votre messagerie Google, activez la validation en deux étapes puis générez un mot de passe d’application sur <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener" style="color:var(--brand-text);text-decoration:underline">myaccount.google.com/apppasswords</a>.</p>
  </div>
  {% if address %}
  <form method="post" style="display:flex;flex-wrap:wrap;gap:10px;margin-bottom:20px">""" + CSRF + """
    <button type="submit" class="btn" name="action" value="pending">Envoyer les e-mails en attente</button>
    <button type="submit" class="btn btn-alt" name="action" value="test">Envoyer un e-mail de test</button>
    {% if smtp_src == 'admin' %}<button type="submit" class="btn btn-danger-outline" name="action" value="disconnect">Déconnecter</button>{% endif %}
  </form>
  {% endif %}

  <div class="panel-card">
    <h3>E-mails en attente d'envoi ({{outbox|length}})</h3>
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>Destinataire</th><th>Objet</th><th>Statut</th></tr></thead>
        <tbody>
          {% for item in outbox %}
          <tr>
            <td>{{item.to}}</td>
            <td>{{item.subject}}</td>
            <td><span class="badge badge-warn">En attente</span></td>
          </tr>
          {% else %}
          <tr><td colspan="3" style="color:var(--mute)">Aucun e-mail en attente d'envoi.</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>
</main>""" + FOOT

VERIFY_PAGE = HEAD + """<main class="page-main page-narrow" style="max-width:600px">
  <a class="back-link" href="{{'/app' if g.me else '/'}}">← Retour à l'accueil</a>
  <div class="page-hero">
    <span class="badge badge-bases">Authenticité ENSET</span>
    <h1>Vérifier un certificat</h1>
    <p>Saisissez l'identifiant unique figurant sur le certificat PDF (ex. <code>CERT-...</code>).</p>
  </div>
  <div class="panel-card" style="margin-bottom:18px">
    <form method="get" action="/verifier">
      <div class="field">
        <label for="verify-id">Identifiant unique du certificat</label>
        <input class="input" id="verify-id" name="id" value="{{cert_id}}" placeholder="CERT-..." required>
      </div>
      <button type="submit" class="btn btn-block">Vérifier l'authenticité</button>
    </form>
  </div>
  {% if cert_id %}
    {% if result %}
    <div class="panel-card" style="border-left:5px solid var(--ok)">
      <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:12px">
        <span class="badge badge-ok">Certificat authentique</span>
        <small style="font-family:Consolas,monospace;color:var(--mute)">{{result.cert_id}}</small>
      </div>
      <h3 style="margin-bottom:8px">{{result.holder}}</h3>
      <p style="margin:0 0 6px;color:var(--ink-2)"><strong>Parcours :</strong> {{result.scope}}</p>
      <p style="margin:0 0 6px;color:var(--ink-2)"><strong>Modules validés :</strong> {{result.modules|join(' • ')}}</p>
      <p style="margin:0;color:var(--ink-2)"><strong>Date d'émission :</strong> {{result.issued_date}}</p>
    </div>
    {% else %}
    <div class="alert alert-err" role="alert"><span>Introuvable : aucun certificat officiel ne correspond à l'identifiant <strong>{{cert_id}}</strong>.</span></div>
    {% endif %}
  {% endif %}
</main>""" + FOOT

SYMPY_PAGE = HEAD + """<main class="page-main page-narrow" style="max-width:740px">
  <a class="back-link" href="/u/{{uid}}">← Retour au tableau de bord</a>
  <div class="page-hero">
    <span class="badge badge-av">Calcul formel</span>
    <h1>Atelier de calcul formel</h1>
    <p>Calculez instantanément des dérivées, primitives, développements, factorisations et racines d'expressions en <code>x</code>.</p>
  </div>
  {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
  <div class="panel-card" style="margin-bottom:18px">
    <form method="post">""" + CSRF + """
      <div class="form-grid-2">
        <div class="field">
          <label for="sym-expr">Expression en x</label>
          <input class="input" id="sym-expr" name="expr" value="{{expr}}" placeholder="Ex. x*exp(x)" required>
        </div>
        <div class="field">
          <label for="sym-op">Opération</label>
          <select class="input" id="sym-op" name="op">
            {% for key, label in operations.items() %}
            <option value="{{key}}" {{'selected' if op == key}}>{{label}}</option>
            {% endfor %}
          </select>
        </div>
      </div>
      <button type="submit" class="btn btn-lg btn-block">Calculer</button>
    </form>
    <div class="cert-extras" style="margin-top:14px">
      <a class="btn btn-alt btn-sm" href="/u/{{uid}}/sympy?expr=x*exp(x)&op=diff">Dériver x·exp(x)</a>
      <a class="btn btn-alt btn-sm" href="/u/{{uid}}/sympy?expr=2*x&op=integrate">Primitive de 2x</a>
      <a class="btn btn-alt btn-sm" href="/u/{{uid}}/sympy?expr=(x%2B1)**2&op=expand">Développer (x+1)²</a>
      <a class="btn btn-alt btn-sm" href="/u/{{uid}}/sympy?expr=x**2-9&op=factor">Factoriser x²−9</a>
      <a class="btn btn-alt btn-sm" href="/u/{{uid}}/sympy?expr=x**2-5*x%2B6&op=solve">Racines de x²−5x+6</a>
    </div>
  </div>
  {% if result %}
  <div class="panel-card" style="border-left:5px solid var(--brand)">
    <span class="badge badge-bases">{{result.label}}</span>
    <p style="margin:12px 0 6px;color:var(--mute);font-size:13px">Expression : <code>{{result.input}}</code></p>
    <pre style="margin:0;padding:16px 18px;border-radius:9px;background:var(--term-bg);color:var(--term-ink);font-family:Consolas,monospace;font-size:15px;overflow-x:auto">{{result.result}}</pre>
  </div>
  {% endif %}
</main>""" + FOOT

ERROR_PAGE = HEAD + """<main class="page-main page-auth">
  <div class="auth-card" style="text-align:center">
    <span class="badge badge-err">Erreur {{code}}</span>
    <h1 style="margin:14px 0 8px;font-size:24px;color:var(--hero-title)">{{title}}</h1>
    <p style="margin:0 0 22px;color:var(--mute)">{{desc}}</p>
    <a class="btn" href="{{'/app' if g.me else '/'}}">Retour à l'accueil</a>
  </div>
</main>""" + FOOT


def get_user(uid):
    db = getattr(g, "db", None) or core.load()
    return db["users"].get(uid) or abort(404)


def _aggregate_skills(done_attempts):
    totals = {}
    for a in done_attempts:
        for skill_name, pair in (a.get("skills") or {}).items():
            if not pair or len(pair) < 2:
                continue
            acc = totals.setdefault(skill_name, [0, 0])
            acc[0] += pair[0]
            acc[1] += pair[1]
    result = []
    for name, (got, total) in totals.items():
        if total <= 0:
            continue
        result.append({
            "name": name,
            "got": got,
            "total": total,
            "pct": round(100 * got / total),
            "label": core.feedback(got, total),
        })
    return result


def view(uid, quiz=None, error=None, db=None):
    data = db if db is not None else (getattr(g, "db", None) or core.load())
    users = core.learners(data)
    user = users.get(uid) or abort(404)
    locked = set(data.get("locked", []))
    is_admin = g.me["role"] == "admin"
    done = [a for a in user["attempts"] if a["done"]]
    open_attempts = [
        {
            "id": a["id"],
            "module": a["module"],
            "title": core.MODULES[a["module"]]["title"],
            "answered": len(a.get("answers") or {}),
            "total": len(a.get("qids") or []),
        }
        for a in user["attempts"]
        if not a["done"] and a["module"] in core.MODULES
    ]
    cards = build_module_cards(user=user, locked=locked, is_admin=is_admin)
    skills = _aggregate_skills(done)
    cert_ctx = build_cert_context(user=user, uid=uid)
    progress = round(100 * sum(core.passed(user, m) for m in core.MODULES) / len(core.MODULES))
    return render_template_string(
        PAGE,
        uid=uid,
        user=user,
        quiz=quiz,
        error=error,
        done=done,
        open_attempts=open_attempts,
        skills=skills,
        progress=progress,
        modules=core.MODULES,
        module_cards=cards,
        total_modules=len(core.MODULES),
        total_questions=len(core.BANK),
        bank=core.BANK,
        options=core.options,
        PASS=core.PASS,
        MAX=core.MAX_TRIES,
        active_nav="modules" if quiz else "programme",
        **cert_ctx,
    )


def download(data, mime, name):
    return Response(data, mimetype=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


def register_routes(app):
    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(403)
    def handle_403(_err):
        return render_template_string(
            ERROR_PAGE,
            code=403,
            title="Accès refusé",
            desc="Vous n'avez pas l'autorisation d'accéder à cette page.",
            active_nav="",
        ), 403

    @app.errorhandler(404)
    def handle_404(_err):
        return render_template_string(
            ERROR_PAGE,
            code=404,
            title="Page introuvable",
            desc="La ressource demandée n'existe pas ou a été déplacée.",
            active_nav="",
        ), 404

    @app.errorhandler(500)
    def handle_500(_err):
        return render_template_string(
            ERROR_PAGE,
            code=500,
            title="Erreur interne",
            desc="Une erreur inattendue s'est produite. Veuillez réessayer dans un instant.",
            active_nav="",
        ), 500

    @app.before_request
    def guard():
        if request.endpoint == "static":
            return
        session.setdefault("csrf", secrets.token_hex(16))
        if request.method == "POST":
            sent_csrf = request.form.get("csrf", "").encode()
            expected_csrf = session["csrf"].encode()
            if not secrets.compare_digest(sent_csrf, expected_csrf):
                abort(400)
        if request.endpoint is None:
            return
        g.db = core.load()
        g.me = g.db["users"].get(session.get("uid"))
        if request.endpoint in ("signin", "register", "confirm_email", "forgot", "reset_password", "home", "verify_cert"):
            return
        if not g.me:
            return redirect(url_for("signin"))
        uid = (request.view_args or {}).get("uid")
        is_admin = g.me["role"] == "admin"
        if request.path.startswith("/admin") and not is_admin:
            abort(403)
        if uid and uid != session["uid"] and not is_admin:
            abort(403)
        if is_admin and request.endpoint in ("begin", "quiz"):
            abort(403)

    def open_session(uid):
        session.clear()
        session["uid"] = uid
        return redirect("/app")

    @app.route("/login", methods=["GET", "POST"])
    def signin():
        error = None
        if request.method == "POST":
            email = request.form.get("email", "")
            password = request.form.get("password", "")
            uid = core.login(email, password)
            if uid:
                return open_session(uid)
            error = "E-mail ou mot de passe incorrect."
        return render_template_string(AUTH, register=False, error=error, active_nav="")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        error = None
        if request.method == "POST":
            fields = [request.form.get(k, "") for k in ("name", "email", "password")]
            try:
                if core.smtp_source():
                    session["pending"] = verification.start(*fields)
                    return redirect(url_for("confirm_email"))
                # Sans SMTP configuré, aucun code ne peut être envoyé.
                uid = uuid.uuid4().hex
                core.add_user(uid, *fields)
                return open_session(uid)
            except ValueError as e:
                error = str(e)
            except core.MAIL_ERRORS:
                error = "Impossible d'envoyer le code. Réessayez plus tard."
        return render_template_string(AUTH, register=True, error=error, active_nav="")

    @app.route("/register/confirmer", methods=["GET", "POST"])
    def confirm_email():
        key = session.get("pending")
        if not key:
            return redirect(url_for("register"))
        error = None
        if request.method == "POST":
            try:
                return open_session(verification.confirm(key, request.form.get("code", "")))
            except ValueError as e:
                error = str(e)
        return render_template_string(CONFIRM, error=error, active_nav="")

    @app.route("/forgot", methods=["GET", "POST"])
    def forgot():
        error = None
        if request.method == "POST":
            try:
                session["reset"] = verification.start_reset(request.form.get("email", ""))
                return redirect(url_for("reset_password"))
            except ValueError as e:
                error = str(e)
        return render_template_string(FORGOT, step=1, error=error, active_nav="")

    @app.route("/reset", methods=["GET", "POST"])
    def reset_password():
        key = session.get("reset")
        if not key:
            return redirect(url_for("forgot"))
        error = None
        if request.method == "POST":
            try:
                verification.reset(key, request.form.get("code", ""), request.form.get("password", ""))
                session.pop("reset", None)
                return redirect(url_for("signin"))
            except ValueError as e:
                error = str(e)
        return render_template_string(FORGOT, step=2, error=error, active_nav="")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect("/login")

    @app.get("/verifier")
    def verify_cert():
        cert_id = (request.args.get("id") or "").strip()
        result = core.verify_certificate(cert_id, db=g.db) if cert_id else None
        return render_template_string(
            VERIFY_PAGE,
            cert_id=cert_id,
            result=result,
            active_nav="certificat",
        )

    @app.route("/u/<uid>/sympy", methods=["GET", "POST"])
    def sympy_lab(uid):
        get_user(uid)
        if request.method == "POST":
            expr = request.form.get("expr", "")
            op = request.form.get("op", "diff")
        else:
            expr = request.args.get("expr", "x*exp(x)")
            op = request.args.get("op", "diff")
        result = None
        error = None
        if request.method == "POST" or ("expr" in request.args and "op" in request.args):
            try:
                result = symbolic.evaluate(expr, op)
            except ValueError as e:
                error = str(e)
        return render_template_string(
            SYMPY_PAGE,
            uid=uid,
            expr=expr,
            op=op,
            operations=symbolic.OPERATIONS,
            result=result,
            error=error,
            active_nav="modules",
        )

    @app.route("/admin", methods=["GET", "POST"])
    def admin():
        error = None
        if request.method == "POST":
            name = request.form.get("name", "")
            email = request.form.get("email", "")
            password = request.form.get("password", "")
            role = "admin" if request.form.get("role") == "admin" else "user"
            try:
                core.add_user(uuid.uuid4().hex, name, email, password, role)
                role_label = "administrateur" if role == "admin" else "apprenant"
                session["message"] = f"Compte {role_label} créé pour {name.strip()} ({email.strip().lower()})."
                return redirect("/admin")
            except ValueError as e:
                error = str(e)
        db = g.db if request.method == "GET" else core.load()
        users = core.learners(db)
        admins = {k: u for k, u in db["users"].items() if u.get("role") == "admin"}
        stats = core.analytics(db)
        outbox_count = len(core.outbox_items())
        return render_template_string(
            ADMIN,
            users=users,
            admins=admins,
            stats=stats,
            modules=core.MODULES,
            passed=core.passed,
            error=error,
            locked=db.get("locked", []),
            message=session.pop("message", None),
            outbox_count=outbox_count,
            gmail_connected=bool(core.gmail_address()),
            db_backend=database.backend_label(core.DB),
            active_nav="admin",
        )

    @app.get("/admin/bilan-global.csv")
    def global_report():
        return download(core.global_report_csv(g.db), "text/csv", "bilan-global.csv")

    @app.route("/admin/gmail", methods=["GET", "POST"])
    def gmail():
        message = None
        if request.method == "POST":
            action = request.form.get("action", "")
            if action == "connect":
                try:
                    core.connect_gmail(request.form.get("email", ""), request.form.get("password", ""))
                    message = "La messagerie est connectée."
                except core.MAIL_ERRORS:
                    message = "Connexion impossible. Vérifiez l'adresse e-mail et le mot de passe d'application."
            elif action == "pending":
                sent, failed = core.send_pending()
                message = f"{sent} e-mails envoyés, {failed} échecs."
            elif action == "test":
                try:
                    _ok, target = core.send_test_email()
                    message = f"E-mail de test envoyé à {target}."
                except core.MAIL_ERRORS:
                    message = "Échec de l'envoi du message de test. Vérifiez vos identifiants de messagerie."
            elif action == "disconnect":
                core.disconnect_gmail()
                message = "La messagerie a été déconnectée."
        return render_template_string(
            GMAIL,
            address=core.gmail_address(),
            smtp_src=core.smtp_source(),
            outbox=core.outbox_items(),
            message=message,
            active_nav="admin",
        )

    @app.post("/admin/module/<mid>/<action>")
    def manage_module(mid, action):
        if mid not in core.MODULES or action not in ("open", "lock", "certify"):
            abort(404)
        if action == "certify":
            total, sent = core.certify_module(mid)
            session["message"] = (
                f"{total} nouveaux certificats générés : {sent} envoyés par e-mail, "
                f"{total - sent} en attente d'envoi."
            )
        else:
            core.set_lock(mid, action == "lock")
            verb = "verrouillé" if action == "lock" else "ouvert"
            session["message"] = f"Module « {core.MODULES[mid]['title']} » {verb}."
        return redirect("/admin")

    @app.get("/u/<uid>/certificat/<mid>.pdf")
    def module_certificate(uid, mid):
        user = get_user(uid)
        if mid not in user.get("module_certs", {}):
            abort(404)
        return download(core.certificate_pdf(user, mid), "application/pdf", f"certificat-{mid}.pdf")

    @app.post("/admin/<uid>/<action>")
    def manage(uid, action):
        db = core.load()
        target = core.learners(db).get(uid)
        if not target or action not in ("reset", "delete"):
            abort(404)
        if action == "reset":
            core.reset_attempts(uid)
            session["message"] = f"Tentatives réinitialisées pour {target['name']}."
        else:
            core.delete_user(uid)
            session["message"] = f"Compte supprimé : {target['name']}."
        return redirect("/admin")

    @app.get("/app")
    def dashboard_home():
        if g.me["role"] == "admin":
            return redirect("/admin")
        return redirect(url_for("dashboard", uid=session["uid"]))

    @app.get("/u/<uid>")
    def dashboard(uid):
        return view(uid, db=g.db)

    @app.post("/u/<uid>/start/<mid>")
    def begin(uid, mid):
        get_user(uid)
        if mid not in core.MODULES:
            abort(404)
        try:
            a = core.start(uid, mid, request.form.get("seed", "").strip())
        except PermissionError as e:
            return view(uid, error=str(e), db=core.load()), 403
        return redirect(url_for("quiz", uid=uid, aid=a["id"]))

    @app.route("/u/<uid>/quiz/<aid>", methods=["GET", "POST"])
    def quiz(uid, aid):
        user = get_user(uid)
        a = next((a for a in user["attempts"] if a["id"] == aid), None) or abort(404)
        if a["done"]:
            return redirect(url_for("dashboard", uid=uid))
        if core.status(user, a["module"], locked=g.db.get("locked", [])) == "fermé":
            return view(uid, error="Ce quiz est verrouillé par l’administrateur.", db=g.db), 403
        if request.method == "POST":
            action = request.form.get("action", "save")
            replies = {k: v for k, v in request.form.items() if k not in ("action", "csrf")}
            finish = action == "finish"
            try:
                core.answer(uid, aid, replies, finish)
            except PermissionError as e:
                return view(uid, error=str(e), db=core.load()), 403
            if finish:
                return redirect(f"/u/{uid}/review/{aid}")
            return redirect(url_for("dashboard", uid=uid))
        return view(uid, quiz=a, db=g.db)

    @app.get("/u/<uid>/bilan.csv")
    def report(uid):
        return download(core.report_csv(get_user(uid)), "text/csv", f"bilan-{uid}.csv")

    @app.get("/u/<uid>/bilan.json")
    def report_json_route(uid):
        return download(core.report_json(get_user(uid)), "application/json", f"bilan-{uid}.json")

    @app.get("/u/<uid>/certificat.pdf")
    def certificate(uid):
        user = get_user(uid)
        if "cert" not in user:
            abort(403)
        return download(core.certificate_pdf(user), "application/pdf", "certificat.pdf")
