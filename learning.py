"""Cours, corrections expliquées et leurs pages."""
from flask import abort, g, render_template_string
import core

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

LESSON = """<main style="max-width:760px;margin:auto"><p><a href="/u/{{uid}}">← Tableau de bord</a></p>
<div class="hero"><h1>{{title}}</h1>Lisez, essayez les exemples, puis passez le quiz.</div>
{% for name,text,code in parts %}<section class="card" style="margin-top:16px"><span class="tag">Étape {{loop.index}} / {{parts|length}}</span><h2>{{name}}</h2><p>{{text}}</p><pre>{{code}}</pre>
<details><summary>Me tester</summary><p>Fermez les yeux et expliquez « {{name}} » avec vos propres mots, puis relisez.</p></details></section>{% endfor %}</main>"""

REVIEW = """<main style="max-width:760px;margin:auto"><p><a href="/u/{{uid}}">← Tableau de bord</a></p>
<div class="hero"><h1>{{a.score}} % : {{'Module réussi, bravo !' if a.passed else 'Encore un effort !'}}</h1>{{title}}</div>
{% if not reveal %}<p class="card">Les bonnes réponses seront visibles après réussite ou après la dernière tentative. <a href="/u/{{uid}}/lesson/{{a.module}}"><u>Relire le cours</u></a></p>{% endif %}
{% for q in a.qids %}{% set item=bank[q] %}{% set ok=a.answers.get(q)==item.good %}<section class="card {{'good' if ok else 'bad'}}" style="margin-top:12px">
<span class="tag">{{item.skill}}</span><p><b>{{item.text}}</b></p><p>{{'✓ Juste' if ok else '✗ À revoir'}} : {{a.answers.get(q,'aucune réponse')}}</p>
{% if reveal %}<p>Bonne réponse : <b>{{item.good}}</b><br>💡 {{why(q)}}</p>{% endif %}</section>{% endfor %}</main>"""

def register(app, head, get_user):
    @app.get("/u/<uid>/lesson/<mid>")
    def lesson(uid, mid):
        user = get_user(uid)
        if mid not in core.MODULES: abort(404)
        req = core.MODULES[mid]["requires"]
        if g.me["role"] != "admin" and req and not core.passed(user, req):
            abort(403)
        return render_template_string(head + LESSON, uid=uid, title=core.MODULES[mid]["title"], parts=LESSONS[mid])

    @app.get("/u/<uid>/review/<aid>")
    def review(uid, aid):
        user = get_user(uid)
        a = next((a for a in user["attempts"] if a["id"] == aid and a["done"]), None) or abort(404)
        mid = a["module"]
        reveal = g.me["role"] == "admin" or core.passed(user, mid) or len(core.attempts(user, mid)) >= core.MAX_TRIES
        why = lambda q: WHY[q.rstrip("0123456789")][int(q[-1])]
        return render_template_string(head + REVIEW, uid=uid, a=a, reveal=reveal, why=why,
                                      bank=core.BANK, title=core.MODULES[mid]["title"])
