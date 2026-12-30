"""Cours, corrections expliquées et leurs pages."""
from flask import abort, g, render_template_string
from apprenda import core

LESSONS = {
"py": [("Les types", "Chaque valeur a un type. Une liste se modifie, un tuple non.", "t = (1, 2)\nprint(7 / 2, 7 // 2)  # 3.5 3"),
       ("Les fonctions", "def crée une fonction. Sans return, elle renvoie None.", "def somme(*args):\n    return sum(args)"),
       ("Le contrôle", "break quitte une boucle ; try/except traite les erreurs.", "for i in range(5):\n    if i == 3: break")],
"data": [("Résumer", "La moyenne est sensible aux extrêmes, la médiane beaucoup moins.", "valeurs : 1, 3, 100\nmédiane = 3 ; moyenne ≈ 34,7"),
         ("Organiser", "CSV stocke un tableau en texte ; un dict associe des clés à des valeurs.", "note = {'Lina': 16}"),
         ("Visualiser", "Courbes : évolution. Histogramme : distribution. Nuage : relation.", "Question d'abord, graphique ensuite.")],
"cf": [("Dériver", "La dérivée mesure la vitesse de variation.", "(x²)' = 2x\n(u·v)' = u'v + uv'"),
       ("Intégrer", "La primitive est l'opération inverse de la dérivée.", "∫ 2x dx = x² + C"),
       ("Algèbre", "Développer et factoriser sont deux opérations inverses.", "a² - b² = (a - b)(a + b)")],
}
WHY = {
"py": ["/ renvoie toujours un float.", "Les crochets créent une liste.", "Un tuple ne peut pas être modifié.", "def déclare une fonction.", "None est le retour par défaut.",
       "*args regroupe les arguments dans un tuple.", "range(5) va de 0 à 4 : 5 valeurs.", "break sort de la boucle, continue passe au tour suivant.", "// est la division entière.", "except intercepte l'erreur levée dans try."],
"data": ["(2+4+9)/3 = 5.", "La médiane est la valeur centrale triée.", "L'écart type mesure l'éloignement à la moyenne.", "Une valeur extrême tire la moyenne.", "CSV sépare les colonnes dans un fichier texte.",
         "Un dict associe clé et valeur.", "NaN signale une valeur manquante.", "Une courbe montre la tendance dans le temps.", "L'histogramme compte les valeurs par intervalle.", "Chaque point croise les deux variables."],
"cf": ["La dérivée de xⁿ est n·xⁿ⁻¹.", "La dérivée du sinus est le cosinus.", "La dérivée de ln(x) est 1/x pour x > 0.", "Règle du produit : exp(x) + x·exp(x).", "La dérivée de x² + C est 2x.",
       "[x²/2] de 0 à 1 donne 1/2.", "La dérivée de sin est cos.", "(a+b)² = a² + 2ab + b².", "Différence de deux carrés.", "2 + 3 = 5 et 2 × 3 = 6."],
}

LESSON = """<main id="contenu" class="page-main page-narrow">
  <a class="back-link" href="/u/{{uid}}">← Retour à l'espace</a>
  <div class="page-hero">
    <span class="badge badge-bases">Cours du module</span>
    <h1>{{title}}</h1>
    <p>Lisez chaque étape, testez les exemples dans Python, puis validez vos acquis avec le quiz.</p>
  </div>
  {% for name,text,code in parts %}
  <section class="lesson-step">
    <span class="badge badge-neutral">Étape {{loop.index}} / {{parts|length}}</span>
    <h2>{{name}}</h2>
    <p>{{text}}</p>
    <pre>{{code}}</pre>
    <details>
      <summary>Me tester</summary>
      <p>Fermez les yeux et expliquez « {{name}} » avec vos propres mots, puis relisez l'exemple.</p>
    </details>
  </section>
  {% endfor %}
  <div class="quiz-actions">
    <a class="btn btn-alt" href="/u/{{uid}}#modules">← Voir tous les modules</a>
    {% if mid == 'cf' %}
    <a class="btn btn-alt" href="/u/{{uid}}/sympy">Ouvrir l'atelier de calcul formel →</a>
    {% endif %}
    {% if can_quiz %}
    <form method="post" action="/u/{{uid}}/start/{{mid}}">
      <input type="hidden" name="csrf" value="{{session.csrf}}">
      <button class="btn" type="submit">{{'Reprendre le quiz' if mod_status == 'en cours' else 'Passer le quiz →'}}</button>
    </form>
    {% endif %}
  </div>
</main>"""

REVIEW = """<main id="contenu" class="page-main page-narrow">
  <a class="back-link" href="/u/{{uid}}">← Retour à l'espace</a>
  <div class="page-hero">
    <span class="badge {{'badge-ok' if a.passed else 'badge-warn'}}">{{'Module validé' if a.passed else 'Tentative enregistrée'}}</span>
    <h1>{{a.score|num}} % — {{'Module réussi, bravo !' if a.passed else 'Encore un effort !'}}</h1>
    <p>{{title}}{% if points_total %} · Note pondérée : <strong>{{points_got}} / {{points_total}}</strong>{% endif %}{% if a.date %} · {{a.date}}{% endif %}</p>
  </div>
  {% if skill_cards %}
  <div class="panel-card" style="margin-bottom:18px">
    <h3>Retour par compétence</h3>
    {% for sk in skill_cards %}
    <div class="skill-row">
      <div class="skill-head">
        <strong>{{sk.name}} <span class="badge {{sk.badge_cls}}" style="margin-left:6px">{{sk.label}}</span></strong>
        <small>{{sk.got}}/{{sk.total}} pts · {{sk.pct}} %</small>
      </div>
      <div class="meter"><i style="width:{{sk.pct}}%"></i></div>
    </div>
    {% endfor %}
  </div>
  {% endif %}
  {% if not reveal %}
  <div class="alert"><span>La correction et les explications ne sont affichées qu'après réussite du module (≥ 70 %). <a href="/u/{{uid}}/lesson/{{a.module}}" style="color:var(--brand-text);font-weight:600;text-decoration:underline">Relire le cours</a></span></div>
  {% endif %}
  {% for q in a.qids %}{% set item=bank[q] %}{% set ok=a.answers.get(q)==item.good %}
  <section class="review-card {{('good' if ok else 'bad') if reveal else ''}}">
    <span class="badge {{'badge-ok' if reveal and ok else 'badge-warn' if reveal else 'badge-neutral'}}">{{item.skill}}</span>
    <p style="margin:10px 0 6px"><strong>{{loop.index}}. {{item.text}}</strong></p>
    {% if reveal %}
    <p style="margin:0;color:var(--ink-2)">{{'✓ Juste' if ok else '✗ À revoir'}} : {{a.answers.get(q,'aucune réponse')}}</p>
    <p style="margin:8px 0 0;font-size:13px;color:var(--ink-2)">Bonne réponse : <strong>{{item.good}}</strong><br>Explication : {{why(q)}}</p>
    {% else %}
    <p style="margin:0;color:var(--ink-2)">Votre réponse : {{a.answers.get(q,'aucune réponse')}}</p>
    {% endif %}
  </section>
  {% endfor %}
  <div class="quiz-actions">
    <a class="btn btn-alt" href="/u/{{uid}}#modules">← Retour aux modules</a>
    {% if next_module_href %}
    <a class="btn" href="{{next_module_href}}">Module suivant →</a>
    {% elif is_last_passed %}
    <a class="btn" href="/u/{{uid}}#certificat">Voir mon certificat →</a>
    {% else %}
    <a class="btn" href="/u/{{uid}}/lesson/{{a.module}}">Relire le cours</a>
    {% endif %}
  </div>
</main>"""


def why_text(qid):
    mid = qid.rstrip("0123456789")
    return WHY[mid][int(qid[len(mid):])]


def register(app, head, get_user, foot=""):
    @app.get("/u/<uid>/lesson/<mid>")
    def lesson(uid, mid):
        user = get_user(uid)
        if mid not in core.MODULES:
            abort(404)
        req = core.MODULES[mid]["requires"]
        if g.me["role"] != "admin" and req and not core.passed(user, req):
            abort(403)
        mod_status = core.status(user, mid)
        can_quiz = g.me["role"] != "admin" and mod_status in ("ouvert", "en cours")
        return render_template_string(
            "{% set page_title = 'Cours · ' ~ title %}" + head + LESSON + foot,
            uid=uid,
            mid=mid,
            title=core.MODULES[mid]["title"],
            parts=LESSONS[mid],
            can_quiz=can_quiz,
            mod_status=mod_status,
            active_nav="modules",
        )

    @app.get("/u/<uid>/review/<aid>")
    def review(uid, aid):
        user = get_user(uid)
        a = next((a for a in user["attempts"] if a["id"] == aid and a["done"]), None) or abort(404)
        mid = a["module"]
        reveal = g.me["role"] == "admin" or core.passed(user, mid)
        points_got, points_total = core.attempt_points(a)
        skill_cards = []
        for s_name, pair in (a.get("skills") or {}).items():
            if not pair or len(pair) < 2 or pair[1] <= 0:
                continue
            label = core.feedback(pair[0], pair[1])
            badge_cls = "badge-ok" if label == "Acquise" else "badge-warn" if label == "À consolider" else "badge-err"
            skill_cards.append({
                "name": s_name,
                "got": pair[0],
                "total": pair[1],
                "pct": round(100 * pair[0] / pair[1]),
                "label": label,
                "badge_cls": badge_cls,
            })
        mids = list(core.MODULES.keys())
        idx = mids.index(mid)
        next_mid = mids[idx + 1] if idx + 1 < len(mids) else None
        passed_mod = core.passed(user, mid)
        next_module_href = f"/u/{uid}/lesson/{next_mid}" if (next_mid and passed_mod) else None
        is_last_passed = bool(user.get("cert") and passed_mod)
        if is_last_passed:
            next_module_href = None
        return render_template_string(
            "{% set page_title = 'Correction · ' ~ title %}" + head + REVIEW + foot,
            uid=uid,
            a=a,
            reveal=reveal,
            why=why_text,
            bank=core.BANK,
            title=core.MODULES[mid]["title"],
            points_got=points_got,
            points_total=points_total,
            skill_cards=skill_cards,
            next_module_href=next_module_href,
            is_last_passed=is_last_passed,
            active_nav="modules",
        )
