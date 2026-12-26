"""Design unique de toute la plateforme (thèmes clair et sombre)."""
CSRF = '<input type="hidden" name="csrf" value="{{session.csrf}}">'

HEAD = """<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ENSET · Plateforme Python</title><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
:root{--v:#14497a;--soft:#e8f0f9;--bg:#f8fafc;--panel:#fff;--ink:#132238;--mute:#64748b;--line:#e2e8f0}
:root[data-theme=dark]{--v:#3b8cc9;--soft:#1e3352;--bg:#111b2c;--panel:#1a2639;--ink:#eef2fa;--mute:#98a6bd;--line:#2c3b55;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.6 Inter,sans-serif;padding-bottom:50px}a{color:inherit;text-decoration:none}
.top{display:flex;gap:28px;align-items:center;flex-wrap:wrap;padding:10px 5vw;background:var(--panel);border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:14px;font-weight:800;line-height:1.2}.brand img{height:42px}
.links{display:flex;gap:26px;margin:auto;flex-wrap:wrap}.links a{padding:6px 0;border-bottom:2px solid transparent}.links a:hover{color:var(--v);border-color:var(--v)}
main{max-width:1240px;margin:auto;padding:32px 24px}h1{font-size:clamp(28px,4vw,44px);color:var(--v);line-height:1.15;margin:12px 0}h2{font-size:20px;margin:32px 0 4px;scroll-margin-top:12px}small{color:var(--mute)}
.card,fieldset,.hero{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px;box-shadow:0 2px 8px #0f172a0a}fieldset{margin:0 0 14px}.hero h1{font-size:30px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px;margin-top:12px}.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(440px,100%),1fr));gap:24px;align-items:center;margin-top:12px}
.tag{display:inline-block;background:var(--soft);color:var(--v);border-radius:20px;padding:2px 11px;font-size:12px;font-weight:600}
button,.btn{display:inline-block;background:var(--v);color:#fff;border:1px solid var(--v);border-radius:7px;padding:9px 18px;font:600 13px Inter,sans-serif;cursor:pointer}button.alt,.btn.alt{background:var(--panel);color:var(--ink);border-color:var(--line)}
input,select{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:9px;font:inherit;max-width:100%}
.meter{height:6px;background:var(--line);border-radius:6px;overflow:hidden;margin:8px 0}.meter i{display:block;height:100%;background:var(--v)}
.win{border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--panel);box-shadow:0 18px 40px #0f172a22}.win header{padding:8px 16px;border-bottom:1px solid var(--line);color:#e0645a}
pre{background:#1e293b;color:#eef2fa;padding:16px;border-radius:8px;overflow-x:auto}.win pre{margin:0;border-radius:0}.win pre.code{background:var(--panel);color:var(--ink);min-height:170px}
.cert{border:6px double #14497a;background:#fffdf6;color:#14233b;text-align:center;padding:24px;border-radius:4px}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px;border-bottom:1px solid var(--line)}
label{display:block;padding:8px 12px}label:has(input[type=radio]){border:1px solid var(--line);border-radius:7px;margin:6px 0;cursor:pointer}label:has(:checked){background:var(--soft);border-color:var(--v)}
.good{border-left:5px solid #23a36b}.bad{border-left:5px solid #e0803a}summary{cursor:pointer;color:var(--v)}
footer{position:fixed;bottom:0;width:100%;text-align:center;font-size:12px;padding:8px;background:var(--panel);border-top:1px solid var(--line);color:var(--mute)}:focus-visible{outline:3px solid #f0a020}
</style>
<script>
let t;try{t=localStorage.getItem('theme')}catch(e){}
document.documentElement.dataset.theme=t||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
function theme(){const d=document.documentElement.dataset;d.theme=d.theme=='dark'?'light':'dark';try{localStorage.setItem('theme',d.theme)}catch(e){}}
function find(q){document.querySelectorAll('[data-module]').forEach(c=>c.hidden=!c.textContent.toLowerCase().includes(q.toLowerCase()))}
</script>
{% set base='/app' if g.me else '/' %}
<header class="top"><a class="brand" href="{{base}}">{% if logo %}<img src="/static/logo.png" alt="ENSET Mohammedia">{% else %}<span class="tag">ENSET</span>{% endif %}<span>PLATEFORME<br>PYTHON</span></a>
<nav class="links"><a href="{{base}}#programme">Programme</a><a href="{{base}}#modules">Modules</a><a href="{{base}}#certificat">Certificat</a>{% if g.me and g.me.role=='admin' %}<a href="/admin">Administration</a>{% endif %}<a href="#apropos">À propos</a></nav>
<input type="search" placeholder="Rechercher un module" aria-label="Rechercher un module" oninput="find(this.value)"><button class="alt" onclick="theme()" aria-label="Changer de thème">◐</button>
{% if g.me %}<span>👤 {{g.me.name}}</span><form method="post" action="/logout">""" + CSRF + """<button>Déconnexion</button></form>{% else %}<a href="/login">Connexion</a><a class="btn" href="/app">Accéder au cours</a>{% endif %}</header>
<footer id="apropos">© 2026 Projet pédagogique · ENSET Mohammedia · Plateforme de formation Python en ligne</footer>
"""

PAGE = HEAD + """<main>{% if quiz %}
<span class="tag">Quiz · graine {{quiz.seed}}</span><h1>{{modules[quiz.module].title}}</h1>
<form method="post">""" + CSRF + """{% for q in quiz.qids %}<fieldset><b>{{loop.index}}. {{bank[q].text}}</b> <span class="tag">{{bank[q].skill}} · poids {{bank[q].weight}}</span>
{% for o in options(quiz,q) %}<label><input type="radio" name="{{q}}" value="{{o}}" {{'checked' if quiz.answers.get(q)==o}}> {{o}}</label>{% endfor %}</fieldset>{% endfor %}
<button class="alt" name="action" value="save">Sauvegarder et quitter</button> <button name="action" value="finish">Terminer le quiz</button></form>
{% else %}{% if error %}<p class="card bad" role="alert">{{error}}</p>{% endif %}
<section class="two" id="programme"><div><span class="tag">🎓 PROGRAMME ACADÉMIQUE ENSET · MOHAMMEDIA</span><h1>Formation en Ligne : Python</h1>
<p>{% if user %}Bienvenue {{user.name}}. Seuil de réussite : {{PASS}} %, {{MAX}} tentatives par module.{% else %}Apprenez les bases, l’analyse de données et le calcul formel avec des cours, des quiz corrigés et un certificat.{% endif %}</p>
<p><a class="btn" href="{{'#modules' if user else '/app'}}">Commencer le cours →</a> <a class="btn alt" href="#modules">Découvrir le programme</a></p>
<p class="card">📖 3 modules &nbsp; ❓ 30 questions &nbsp; 🏅 Certificat PDF &nbsp; 💻 100 % en ligne</p></div>
<div class="win"><header>● ● ● <small>main.py</small></header><pre class="code"># Formation Python - ENSET Mohammedia

def bienvenue(nom):
    print(f"Bonjour {nom} !")

bienvenue("Étudiant ENSET")</pre><pre>$ python main.py
> Bonjour Étudiant ENSET !</pre></div></section>

<h2 id="modules">Modules du programme</h2><small>Progression structurée, du débutant à la certification</small>
<div class="grid">{% for m,mod in modules.items() %}{% set scores=attempts(user,m)|selectattr('done')|map(attribute='score')|list if user else [] %}{% set pct=100 if user and passed(user,m) else (scores|max if scores else 0) %}
<article class="card" data-module><span class="tag">{{info[m][0]}}</span>{% if user %} <span class="tag">{{status(user,m)}}</span>{% endif %}<h3>0{{loop.index}}. {{mod.title}}</h3><small>{{info[m][1]}}</small>
<div class="meter"><i style="width:{{pct}}%"></i></div><small>{{pct|round|int}} % · 10 questions{% if user %} · {{attempts(user,m)|length}}/{{MAX}} tentatives{% endif %}</small>
{% if user %}{% if g.me.role=='admin' or not mod.requires or passed(user,mod.requires) %}<p><a class="btn alt" href="/u/{{uid}}/lesson/{{m}}">📘 Lire le cours</a></p>{% endif %}
{% set s=status(user,m) %}{% if s in ['ouvert','en cours'] and g.me.role!='admin' %}<form method="post" action="/u/{{uid}}/start/{{m}}">""" + CSRF + """{% if s=='ouvert' %}<input name="seed" placeholder="Graine (facultative)"> {% endif %}<button>{{'Reprendre' if s=='en cours' else 'Passer le quiz'}}</button></form>{% endif %}{% endif %}</article>{% endfor %}</div>

<h2 id="certificat">Certificat de formation</h2><small>Disponible après validation des trois modules</small>
<div class="two"><div class="card">{% if user and user.cert %}<p><b>Votre certificat est prêt.</b></p><a class="btn" href="/u/{{uid}}/certificat.pdf">Télécharger le certificat (PDF)</a>
{% else %}<p><b>🔒 Certificat verrouillé</b></p><p>Validez les trois modules avec au moins {{PASS}} %.</p>{% endif %}
{% if user %}{% for m in user.module_certs or {} %}<p><a class="btn alt" href="/u/{{uid}}/certificat/{{m}}.pdf">Certificat : {{modules[m].title}}</a></p>{% endfor %}<p><a class="btn alt" href="/u/{{uid}}/bilan.csv">Exporter mon bilan (CSV)</a></p>{% endif %}</div>
<div class="cert"><small>APERÇU{% if not (user and user.cert) %} · NON VALIDE{% endif %}</small><h2>CERTIFICAT DE RÉUSSITE</h2><p>Formation Python</p><h3>{{user.name if user else 'Votre nom'}}</h3><small>{{user.cert if user and user.cert else 'Identifiant attribué à la réussite'}}</small></div></div>

{% if user %}<h2>Ma progression</h2><div class="two" style="align-items:start"><div class="card">{% set sk={} %}{% for a in done %}{% set _=sk.update(a.skills) %}{% endfor %}
{% for k,v in sk.items() %}{% set p=(100*v[0]/v[1])|round|int %}<b>{{k}}</b> <small>{{p}} % · {{feedback(*v)}}</small><div class="meter"><i style="width:{{p}}%"></i></div>{% else %}Passez un quiz pour voir vos compétences.{% endfor %}</div>
<div class="card" style="overflow-x:auto"><table><tr><th>Module<th>Score<th>Correction</tr>{% for a in done|reverse %}<tr><td>{{modules[a.module].title}}<br><small>{{a.date}}</small><td>{{a.score}} %<td><a class="tag" href="/u/{{uid}}/review/{{a.id}}">Voir</a></tr>{% else %}<tr><td colspan="3">Aucun résultat.</tr>{% endfor %}</table></div></div>{% endif %}
{% endif %}</main>"""
