"""Design unique de toute la plateforme ENSET Mohammedia (thèmes clair et sombre)."""
from datetime import datetime
from apprenda import core
from apprenda.web import learning

CSRF = '<input type="hidden" name="csrf" value="{{session.csrf}}">'

FR_MONTHS = (
    "", "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)

MODULE_META = {
    "py": {
        "level": "Bases",
        "badge": "bases",
        "desc": "Variables, types, fonctions, boucles et gestion des exceptions.",
        "icon": "terminal",
    },
    "data": {
        "level": "Intermédiaire",
        "badge": "inter",
        "desc": "Statistiques, structures de données, fichiers CSV et visualisation.",
        "icon": "braces",
    },
    "cf": {
        "level": "Avancé",
        "badge": "av",
        "desc": "Dérivées, intégration, primitives et calcul algébrique symbolique.",
        "icon": "nodes",
    },
}

STATUS_DISPLAY = {
    "validé": ("Terminé", "status-done"),
    "en cours": ("En cours", "status-active"),
    "ouvert": ("Disponible", "status-done"),
    "verrouillé": ("Verrouillé", "status-locked"),
    "fermé": ("Fermé", "status-closed"),
    "épuisé": ("Épuisé", "status-closed"),
}


def format_fr_date(value=None):
    """Formate une date en français sans dépendre de la locale système."""
    dt = None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        token = value.strip().split(" ")[0]
        for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(token, fmt)
                break
            except ValueError:
                pass
        if dt is None:
            return value.strip()
    if dt is None:
        dt = datetime.now()
    return f"{dt.day} {FR_MONTHS[dt.month]} {dt.year}"


def format_num(value):
    """Affiche un nombre à la française, sans décimale inutile."""
    if value is None:
        return "—"
    return f"{round(float(value), 1):g}".replace(".", ",")


def question_counts():
    counts = {}
    for qid in core.BANK:
        mid = qid.rstrip("0123456789")
        counts[mid] = counts.get(mid, 0) + 1
    return counts


def build_module_cards(user=None, locked=None, is_admin=False):
    q_counts = question_counts()
    cards = []
    for idx, (mid, mod) in enumerate(core.MODULES.items(), start=1):
        meta = MODULE_META.get(mid, {
            "level": "Module",
            "badge": "bases",
            "desc": "Cours interactif et évaluation certifiante.",
            "icon": "terminal",
        })
        lesson_count = len(learning.LESSONS.get(mid, []))
        q_count = q_counts.get(mid, 0)
        req = mod["requires"]
        req_title = core.MODULES[req]["title"] if req and req in core.MODULES else ""

        if user:
            raw_status = core.status(user, mid, locked=locked)
            tries_list = core.attempts(user, mid)
            tries = len(tries_list)
            done_scores = [a["score"] for a in tries_list if a["done"] and a["score"] is not None]
            if core.passed(user, mid):
                pct = 100
            elif done_scores:
                pct = round(max(done_scores))
            else:
                open_attempt = next((a for a in tries_list if not a["done"]), None)
                if open_attempt and open_attempt["qids"]:
                    pct = round(100 * len(open_attempt["answers"]) / len(open_attempt["qids"]))
                else:
                    pct = 0
            label, cls = STATUS_DISPLAY.get(raw_status, (raw_status.capitalize(), "status-locked"))
            can_lesson = bool(is_admin or not req or core.passed(user, req))
            can_quiz = bool(not is_admin and raw_status in ("ouvert", "en cours"))
        else:
            raw_status = "public"
            tries = 0
            pct = 0
            label = "À découvrir"
            cls = "status-locked"
            can_lesson = False
            can_quiz = False

        cards.append({
            "mid": mid,
            "index": f"{idx:02d}",
            "title": mod["title"],
            "level": meta["level"],
            "badge": meta["badge"],
            "desc": meta["desc"],
            "icon": meta["icon"],
            "lesson_count": lesson_count,
            "question_count": q_count,
            "pct": pct,
            "status_raw": raw_status,
            "status_label": label,
            "status_cls": cls,
            "tries": tries,
            "can_lesson": can_lesson,
            "can_quiz": can_quiz,
            "requires_title": req_title,
        })
    return cards


def build_cert_context(user=None, uid=None):
    is_auth = user is not None
    total_modules = len(core.MODULES)
    passed_modules_count = sum(core.passed(user, m) for m in core.MODULES) if user else 0
    default_name = user["name"] if user else "Attribué depuis votre compte"
    final_date_raw = user.get("cert_date") if user else None
    final_unlocked = bool(user and user.get("cert"))
    default_date = format_fr_date(final_date_raw) if final_unlocked else "Attribuée à la délivrance"
    final_href = (f"/u/{uid}/certificat.pdf" if final_unlocked and uid else "") if is_auth else "/app"
    btn_label = "Télécharger votre certificat" if is_auth else "Commencer le cours pour avoir votre certificat"

    tracks = [{
        "value": "final",
        "label": "Formation Python - ENSET Mohammedia",
        "subtitle": "FORMATION PYTHON",
        "desc": "Pour avoir validé avec succès l'ensemble des modules de la formation Python à l'ENSET Mohammedia.",
        "cert_id": user["cert"] if final_unlocked else "APERÇU · IDENTIFIANT ATTRIBUÉ À LA RÉUSSITE",
        "href": final_href,
        "locked": "0" if final_unlocked else "1",
        "date": default_date,
        "button": btn_label,
        "lock_reason": (
            f"Progression : {passed_modules_count} / {total_modules} modules validés. Validez tous les modules (≥ {core.PASS} %) pour débloquer."
            if is_auth
            else f"Connectez-vous et validez la formation (≥ {core.PASS} %) pour débloquer votre certificat officiel."
        ),
        "note": (
            "Certificat officiel prêt au téléchargement."
            if final_unlocked
            else f"Verrouillé : validez les {total_modules} modules (≥ {core.PASS} %) pour activer le téléchargement."
            if is_auth
            else f"Connectez-vous et validez les {total_modules} modules (≥ {core.PASS} %) pour obtenir le PDF officiel."
        ),
    }]

    module_links = []
    mod_certs = (user.get("module_certs") or {}) if user else {}
    mod_dates = (user.get("module_cert_dates") or {}) if user else {}
    for mid, mod in core.MODULES.items():
        unlocked = mid in mod_certs
        module_passed = bool(user and core.passed(user, mid))
        cert_id = mod_certs.get(mid, "APERÇU · IDENTIFIANT ATTRIBUÉ À LA RÉUSSITE")
        href = (f"/u/{uid}/certificat/{mid}.pdf" if unlocked and uid else "") if is_auth else "/app"
        tracks.append({
            "value": mid,
            "label": f"Module : {mod['title']} - ENSET Mohammedia",
            "subtitle": mod["title"].upper(),
            "desc": f"Pour avoir validé avec succès le module « {mod['title']} » à l'ENSET Mohammedia.",
            "cert_id": cert_id,
            "href": href,
            "locked": "0" if unlocked else "1",
            "date": format_fr_date(mod_dates.get(mid)) if unlocked else "Attribuée à la délivrance",
            "button": btn_label,
            "lock_reason": (
                "Module validé — en attente de délivrance par l'administration."
                if (is_auth and module_passed)
                else f"Validez le module « {mod['title']} » (≥ {core.PASS} %) pour débloquer cette attestation."
                if is_auth
                else f"Connectez-vous et validez la formation (≥ {core.PASS} %) pour débloquer votre certificat officiel."
            ),
            "note": (
                "Attestation de module prête au téléchargement."
                if unlocked
                else "Verrouillé : attestation délivrée par l'administration après validation du module."
            ),
        })
        if unlocked and uid:
            module_links.append({
                "mid": mid,
                "title": mod["title"],
                "href": f"/u/{uid}/certificat/{mid}.pdf",
                "date": format_fr_date(mod_dates.get(mid)),
            })

    return {
        "cert_default_name": default_name,
        "cert_default_date": default_date,
        "cert_tracks": tracks,
        "cert_final_unlocked": final_unlocked,
        "cert_any_unlocked": bool(final_unlocked or module_links),
        "cert_passed_count": passed_modules_count,
        "cert_total_modules": total_modules,
        "cert_module_links": module_links,
    }


def _module_icon_svg(icon_name):
    if icon_name == "terminal":
        return (
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<rect x="3" y="4" width="18" height="16" rx="2.5"></rect>'
            '<polyline points="7 9 10 12 7 15"></polyline><line x1="12" y1="15" x2="16" y2="15"></line></svg>'
        )
    if icon_name == "braces":
        return (
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<path d="M8 4C6.5 4 6 5 6 6.5V9.5C6 11 5 12 4 12C5 12 6 13 6 14.5V17.5C6 19 6.5 20 8 20"></path>'
            '<path d="M16 4C17.5 4 18 5 18 6.5V9.5C18 11 19 12 20 12C19 12 18 13 18 14.5V17.5C18 19 17.5 20 16 20"></path>'
            '<line x1="10" y1="12" x2="14" y2="12"></line></svg>'
        )
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<rect x="9" y="3" width="6" height="5" rx="1"></rect>'
        '<rect x="3" y="16" width="6" height="5" rx="1"></rect>'
        '<rect x="15" y="16" width="6" height="5" rx="1"></rect>'
        '<path d="M12 8v4M6 16v-2a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v2"></path></svg>'
    )


BRAND_LOGO_SVG = """<span class="brand-mark" aria-hidden="true">
  <svg class="brand-uh2" viewBox="0 0 38 36" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M3 5h4v12c0 3.3 1.7 5 4.8 5s4.8-1.7 4.8-5V5h4v12.2C20.6 22.8 17.2 26 11.8 26S3 22.8 3 17.2V5z" fill="currentColor"/>
    <path d="M23 5h4v8h5V5h4v20h-4v-8.5h-5V25h-4V5z" fill="currentColor"/>
    <path d="M3 29.5h33" stroke="currentColor" stroke-width="2" stroke-linecap="round" opacity="0.55"/>
    <text x="19.5" y="34.5" text-anchor="middle" font-size="5.5" font-weight="800" fill="currentColor" letter-spacing="0.08em">UH2C</text>
  </svg>
  <span class="brand-sep"></span>
  <span class="brand-enset">ENSET</span>
</span>"""

CORNER_FLOURISH_SVG = """<svg class="cert-corner {pos}" viewBox="0 0 40 40" fill="none" aria-hidden="true">
  <path d="M2 2h30M2 2v30" stroke="currentColor" stroke-width="1.2"/>
  <path d="M2 10c6 0 10-4 10-10" stroke="currentColor" stroke-width="1"/>
  <path d="M6 6c4 0 8 4 8 8-4 0-8-4-8-8z" fill="currentColor" opacity="0.2"/>
  <circle cx="15" cy="5" r="1.4" fill="currentColor"/>
  <circle cx="5" cy="15" r="1.4" fill="currentColor"/>
</svg>"""

SEAL_SVG = """<svg class="cert-seal" viewBox="0 0 48 48" fill="none" aria-hidden="true">
  <path d="M18 30l-4 14 7-3 3 4 3-13" fill="#c59b3f" opacity="0.85"/>
  <path d="M30 30l4 14-7-3-3 4-3-13" fill="#b3872e" opacity="0.85"/>
  <circle cx="24" cy="21" r="15" fill="#c59b3f"/>
  <circle cx="24" cy="21" r="12" fill="#102a4c"/>
  <circle cx="24" cy="21" r="9.5" stroke="#e4c26b" stroke-width="0.9" stroke-dasharray="2 2"/>
  <text x="24" y="23.2" text-anchor="middle" font-size="6" font-weight="800" fill="#f3d88b" letter-spacing="0.06em">VALIDÉ</text>
</svg>"""

HEAD = """<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{% if page_title %}{{page_title}} · {% endif %}ENSET Mohammedia · Formation Python</title>
  <meta name="description" content="Formation Python en ligne de l'ENSET Mohammedia : cours, quiz et certificats.">
  <link rel="icon" type="image/svg+xml" href="/static/favicon.svg">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/static/style.css">
  <script>
    (function(){
      var t = null;
      try { t = localStorage.getItem('theme'); } catch (e) {}
      if (t !== 'dark' && t !== 'light') {
        t = (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
      }
      document.documentElement.dataset.theme = t;
    })();
  </script>
</head>
<body>
{% set is_admin_nav = g.me and g.me.role == 'admin' %}
{% set base = '/u/' ~ session.uid if g.me and not is_admin_nav else '/' %}
{% set cur = active_nav if active_nav is defined else 'programme' %}
<a class="skip-link" href="#contenu">Aller au contenu</a>
<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="{{'/admin' if is_admin_nav else base}}" aria-label="ENSET Mohammedia">
      {% if logo %}<img class="brand-logo-img brand-logo-light" src="{{logo_light}}" alt="ENSET Mohammedia"><img class="brand-logo-img brand-logo-dark" src="{{logo_dark}}" alt="ENSET Mohammedia">{% else %}""" + BRAND_LOGO_SVG + """{% endif %}
    </a>

    <nav class="nav-links" aria-label="Navigation principale">
      {% if is_admin_nav %}
      <a class="nav-link {{'active' if cur == 'admin'}}" href="/admin">Espace</a>
      <a class="nav-link" href="/admin#apprenants">Apprenants</a>
      <a class="nav-link {{'active' if cur == 'bilan'}}" href="/admin/bilan">Bilan</a>
      <a class="nav-link {{'active' if cur == 'messagerie'}}" href="/messages">Messagerie{% if unread_messages %}<span class="nav-count">{{unread_messages}}</span>{% endif %}</a>
      {% else %}
      <a class="nav-link {{'active' if cur == 'programme'}}" href="{{base}}#programme">Programme</a>
      <a class="nav-link {{'active' if cur == 'modules'}}" href="{{base}}#modules">Modules</a>
      <a class="nav-link {{'active' if cur == 'certificat'}}" href="{{base}}#certificat">Certificat</a>
      {% if g.me %}<a class="nav-link {{'active' if cur == 'messagerie'}}" href="/messages">Messagerie{% if unread_messages %}<span class="nav-count">{{unread_messages}}</span>{% endif %}</a>{% endif %}
      {% endif %}
      <button type="button" class="nav-link" data-modal-open="modal-ressources">Ressources</button>
      <a class="nav-link" href="#apropos">À propos</a>
    </nav>

    <div class="topbar-actions">
      <form class="search-box" role="search" action="{{'/admin/bilan' if is_admin_nav else base}}" method="get">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="11" cy="11" r="7"></circle><line x1="20" y1="20" x2="16.2" y2="16.2"></line>
        </svg>
        {% if is_admin_nav %}
        <input type="search" name="q" placeholder="Rechercher..." aria-label="Rechercher un apprenant">
        {% else %}
        <input type="search" data-search-input data-search-base="{{base}}" placeholder="Rechercher..." aria-label="Rechercher un module">
        {% endif %}
      </form>

      <button type="button" class="theme-switch" role="switch" aria-checked="false" aria-label="Basculer entre le mode clair et le mode sombre" data-theme-toggle>
        <span class="switch-icon switch-icon-moon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"></path>
          </svg>
        </span>
        <span class="switch-icon switch-icon-sun" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="4"></circle>
            <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"></path>
          </svg>
        </span>
        <span class="switch-knob" aria-hidden="true"></span>
      </button>

      <div class="popover-wrap">
        <button type="button" class="icon-btn" aria-label="Notifications" aria-expanded="false" aria-controls="pop-notifs" data-popover-toggle="pop-notifs">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"></path>
            <path d="M13.73 21a2 2 0 0 1-3.46 0"></path>
          </svg>
          {% if unread_messages %}<span class="icon-dot" aria-hidden="true"></span>{% endif %}
        </button>
        <div class="popover" id="pop-notifs" data-popover hidden>
          <div class="popover-head"><span>Notifications</span><span class="badge badge-bases">Info</span></div>
          {% if unread_messages %}<a class="notif-item notif-link" href="/messages"><strong>{{unread_messages}} conversation{{'s' if unread_messages > 1}} non lue{{'s' if unread_messages > 1}}</strong>Ouvrir la messagerie</a>{% endif %}
          {% if g.me and g.me.role == 'admin' %}
          <div class="notif-item"><strong>Espace administrateur</strong>Gérez les modules, comptes apprenants et l'envoi des certificats.</div>
          <div class="notif-item"><strong>Messagerie</strong>Écrivez à un apprenant, à un groupe ou à tout le monde.</div>
          {% elif g.me %}
          <div class="notif-item"><strong>Bienvenue {{g.me.name}}</strong>Seuil de validation : {{PASS if PASS is defined else 70}} % par module ({{MAX if MAX is defined else 3}} tentatives).</div>
          <div class="notif-item"><strong>Certificat officiel</strong>Disponible automatiquement dès que tous les modules sont validés.</div>
          {% else %}
          <div class="notif-item"><strong>Plateforme ouverte</strong>Parcourez les modules Python, Data et Calcul formel à votre rythme.</div>
          <div class="notif-item"><strong>Attestation ENSET</strong>Connectez-vous pour passer les quiz et obtenir votre certificat PDF.</div>
          {% endif %}
        </div>
      </div>

      <div class="popover-wrap">
        <button type="button" class="icon-btn" aria-label="Compte utilisateur" aria-expanded="false" aria-controls="pop-profile" data-popover-toggle="pop-profile">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
            <circle cx="12" cy="7" r="4"></circle>
          </svg>
        </button>
        <div class="popover" id="pop-profile" data-popover hidden>
          {% if g.me %}
          <div class="popover-head"><span>{{g.me.name}}</span><span class="badge {{'badge-av' if g.me.role == 'admin' else 'badge-bases'}}">{{'Admin' if g.me.role == 'admin' else 'Apprenant'}}</span></div>
          <div style="font-size:12px;color:var(--mute);margin:0 0 8px;padding:0 10px;word-break:break-all">{{g.me.email}}</div>
          <a class="popover-item" href="/app">Mon espace</a>
          <a class="popover-item" href="/messages">Messagerie</a>
          <form method="post" action="/logout">""" + CSRF + """<button type="submit" class="popover-item danger">Déconnexion</button></form>
          {% else %}
          <div class="popover-head"><span>Votre espace</span></div>
          <a class="popover-item" href="/login">Se connecter</a>
          <a class="popover-item" href="/register">Créer un compte</a>
          {% endif %}
        </div>
      </div>

      {% if g.me %}
      <form class="btn-cta-desktop" method="post" action="/logout" style="margin:0">""" + CSRF + """
        <button type="submit" class="btn btn-alt">Déconnexion</button>
      </form>
      {% else %}
      <a class="btn btn-cta-desktop" href="/app">Accéder au cours</a>
      {% endif %}

      <button type="button" class="icon-btn mobile-toggle" aria-label="Ouvrir le menu" aria-expanded="false" aria-controls="mobile-nav" data-mobile-toggle>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <line x1="3" y1="6" x2="21" y2="6"></line><line x1="3" y1="12" x2="21" y2="12"></line><line x1="3" y1="18" x2="21" y2="18"></line>
        </svg>
      </button>
    </div>
  </div>

  <nav class="mobile-nav" id="mobile-nav" aria-label="Navigation mobile" hidden>
    <form class="search-box" role="search" action="{{'/admin/bilan' if is_admin_nav else base}}" method="get">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <circle cx="11" cy="11" r="7"></circle><line x1="20" y1="20" x2="16.2" y2="16.2"></line>
      </svg>
      {% if is_admin_nav %}
      <input type="search" name="q" placeholder="Rechercher un apprenant..." aria-label="Rechercher un apprenant">
      {% else %}
      <input type="search" data-search-input data-search-base="{{base}}" placeholder="Rechercher un module..." aria-label="Rechercher un module">
      {% endif %}
    </form>
    {% if is_admin_nav %}
    <a class="nav-link" href="/admin">Espace</a>
    <a class="nav-link" href="/admin#apprenants">Apprenants</a>
    <a class="nav-link" href="/admin/bilan">Bilan</a>
    <a class="nav-link" href="/messages">Messagerie{% if unread_messages %}<span class="nav-count">{{unread_messages}}</span>{% endif %}</a>
    {% else %}
    <a class="nav-link" href="{{base}}#programme">Programme</a>
    <a class="nav-link" href="{{base}}#modules">Modules</a>
    <a class="nav-link" href="{{base}}#certificat">Certificat</a>
    {% if g.me %}<a class="nav-link" href="/messages">Messagerie{% if unread_messages %}<span class="nav-count">{{unread_messages}}</span>{% endif %}</a>{% endif %}
    {% endif %}
    <button type="button" class="nav-link" style="text-align:left" data-modal-open="modal-ressources">Ressources</button>
    <a class="nav-link" href="#apropos">À propos</a>
    {% if g.me %}
    <form method="post" action="/logout" style="margin-top:6px">""" + CSRF + """<button type="submit" class="btn btn-alt btn-block">Déconnexion</button></form>
    {% else %}
    <div style="display:flex;gap:8px;margin-top:6px">
      <a class="btn btn-alt" style="flex:1" href="/login">Connexion</a>
      <a class="btn" style="flex:1" href="/app">Accéder au cours</a>
    </div>
    {% endif %}
  </nav>
</header>
"""

FOOT = """<footer class="site-footer" id="apropos">
  © 2026 ENSET Mohammedia - Université Hassan II de Casablanca • Formation en Ligne Python •
  <button type="button" class="footer-link" data-modal-open="modal-mentions">Mentions légales</button> •
  <button type="button" class="footer-link" data-modal-open="modal-contact">Contact</button>
</footer>

<div class="modal-backdrop" id="modal-ressources" data-modal hidden role="dialog" aria-modal="true" aria-labelledby="title-ressources">
  <div class="modal-dialog">
    <div class="modal-head">
      <h3 id="title-ressources">Ressources de la formation</h3>
      <button type="button" class="icon-btn" data-modal-close aria-label="Fermer">✕</button>
    </div>
    <div class="modal-body">
      <p style="margin-top:0">Tout le nécessaire pour réussir le parcours Python de l'ENSET Mohammedia :</p>
      <ul>
        <li><strong>Prérequis :</strong> Python 3.9 ou plus récent installé sur votre poste.</li>
        <li><strong>Validation :</strong> quiz de 5 questions tirées d'une banque de 10 questions par module, seuil de réussite fixé à 70 %, 3 tentatives par module.</li>
        <li><strong>Cours intégrés :</strong> chaque module dispose d'un rappel synthétique et de corrections expliquées après réussite ou fin des tentatives.</li>
        {% if g.me and uid is defined and uid %}
        <li><strong>Calcul formel :</strong> <a href="/u/{{uid}}/sympy" style="color:var(--brand-text);text-decoration:underline">Ouvrir l'atelier interactif</a>.</li>
        {% endif %}
        <li><strong>Documentation :</strong> <a href="https://docs.python.org/fr/3/" target="_blank" rel="noopener" style="color:var(--brand-text);text-decoration:underline">Documentation officielle Python (FR)</a>.</li>
      </ul>
    </div>
    <div class="modal-foot"><button type="button" class="btn" data-modal-close>Fermer</button></div>
  </div>
</div>

<div class="modal-backdrop" id="modal-mentions" data-modal hidden role="dialog" aria-modal="true" aria-labelledby="title-mentions">
  <div class="modal-dialog">
    <div class="modal-head">
      <h3 id="title-mentions">Mentions légales</h3>
      <button type="button" class="icon-btn" data-modal-close aria-label="Fermer">✕</button>
    </div>
    <div class="modal-body">
      <p style="margin-top:0"><strong>Établissement :</strong> ENSET Mohammedia — Université Hassan II de Casablanca.</p>
      <p><strong>Objet :</strong> Projet pédagogique de formation en ligne en programmation Python avec suivi des compétences et génération de certificats PDF.</p>
      <p style="margin-bottom:0"><strong>Confidentialité :</strong> Les données des comptes et résultats pédagogiques sont traitées exclusivement dans le cadre du suivi académique de la formation.</p>
    </div>
    <div class="modal-foot"><button type="button" class="btn" data-modal-close>Fermer</button></div>
  </div>
</div>

<div class="modal-backdrop" id="modal-contact" data-modal hidden role="dialog" aria-modal="true" aria-labelledby="title-contact">
  <div class="modal-dialog">
    <div class="modal-head">
      <h3 id="title-contact">Contact</h3>
      <button type="button" class="icon-btn" data-modal-close aria-label="Fermer">✕</button>
    </div>
    <div class="modal-body">
      <p style="margin-top:0"><strong>ENSET Mohammedia</strong><br>Boulevard Hassan II, B.P. 159, Mohammedia — Maroc</p>
      <p style="margin-bottom:0">Pour toute question concernant vos accès, vos évaluations ou vos attestations, adressez-vous au secrétariat pédagogique de la formation.</p>
    </div>
    <div class="modal-foot"><button type="button" class="btn" data-modal-close>Fermer</button></div>
  </div>
</div>

<div class="modal-backdrop" id="modal-user-detail" data-modal hidden role="dialog" aria-modal="true" aria-labelledby="title-user-detail">
  <div class="modal-dialog modal-dialog-lg">
    <div class="modal-head">
      <div>
        <h3 id="title-user-detail">Détails de l'apprenant</h3>
        <div id="user-detail-sub" class="modal-sub"></div>
      </div>
      <button type="button" class="icon-btn" data-modal-close aria-label="Fermer">✕</button>
    </div>
    <div class="modal-body" id="user-detail-body">
      <p style="margin:0;color:var(--mute)">Chargement des informations...</p>
    </div>
    <div class="modal-foot" id="user-detail-foot">
      <a class="btn btn-alt btn-sm" id="user-detail-space" href="#" hidden>Voir l'espace</a>
      <a class="btn btn-alt btn-sm" id="user-detail-csv" href="#" hidden>Exporter CSV</a>
      <button type="button" class="btn btn-sm" data-modal-close>Fermer</button>
    </div>
  </div>
</div>

<div class="modal-backdrop" id="modal-confirm" data-modal hidden role="alertdialog" aria-modal="true" aria-labelledby="title-confirm" aria-describedby="confirm-text">
  <div class="modal-dialog modal-dialog-sm">
    <div class="modal-head"><h3 id="title-confirm">Confirmation</h3></div>
    <div class="modal-body"><p id="confirm-text" style="margin:0"></p></div>
    <div class="modal-foot">
      <button type="button" class="btn btn-alt" data-modal-close>Annuler</button>
      <button type="button" class="btn" id="confirm-ok">Confirmer</button>
    </div>
  </div>
</div>

<script src="/static/app.js"></script>
</body>
</html>
"""

PAGE = "{% set page_title = ('Quiz · ' ~ modules[quiz.module].title) if quiz else ('Mon espace' if user else '') %}" + HEAD + """<main id="contenu" class="page-main{{' page-narrow' if quiz}}">
{% if quiz %}
  <a class="back-link" href="/u/{{uid}}">← Retour à l'espace</a>
  <div class="page-hero">
    <span class="badge badge-bases">Évaluation · Session {{quiz.seed}}</span>
    <h1>{{modules[quiz.module].title}}</h1>
    <p>Répondez aux {{quiz.qids|length}} questions puis cliquez sur « Terminer le quiz » pour enregistrer votre score (seuil : {{PASS}} %).</p>
  </div>
  <div class="quiz-progress-bar">
    <span id="quiz-counter" data-total="{{quiz.qids|length}}">0 / {{quiz.qids|length}} questions répondues</span>
    <div class="meter" aria-hidden="true"><i id="quiz-meter" style="width:{{(100 * quiz.answers|length / quiz.qids|length)|round|int if quiz.qids else 0}}%"></i></div>
  </div>
  <form method="post" id="quiz-form">""" + CSRF + """
    {% for q in quiz.qids %}
    <fieldset class="question-card">
      <div class="question-head">
        <strong>{{loop.index}}. {{bank[q].text}}</strong>
        <span class="badge badge-neutral">{{bank[q].skill}} · {{bank[q].weight}} pt{{'s' if bank[q].weight > 1 else ''}}</span>
      </div>
      {% for o in options(quiz, q) %}
      <label class="option-label">
        <input type="radio" name="{{q}}" value="{{o}}" {{'checked' if quiz.answers.get(q) == o}}>
        <span>{{o}}</span>
      </label>
      {% endfor %}
    </fieldset>
    {% endfor %}
    <div class="quiz-actions">
      <button type="submit" class="btn btn-alt" name="action" value="save">Sauvegarder et quitter</button>
      <button type="submit" class="btn" name="action" value="finish">Terminer le quiz →</button>
    </div>
  </form>
{% else %}
  {% if user and is_admin_nav %}<a class="back-link" href="/admin#apprenants">← Retour aux apprenants</a>{% endif %}
  {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}

  <!-- HERO SECTION -->
  <section class="hero-section" id="programme">
    <div>
      <span class="hero-badge">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M22 10L12 5 2 10l10 5 10-5z"></path>
          <path d="M6 12v5c0 1.7 2.7 3 6 3s6-1.3 6-3v-5"></path>
        </svg>
        Programme académique ENSET • Mohammedia
      </span>
      <h1 class="hero-title">Formation en Ligne : Python</h1>
      <p class="hero-lead">Maîtrisez la programmation de base à l'expertise avec l'ENSET Mohammedia</p>
      <p class="hero-desc">
        {% if user %}
        Bienvenue <strong>{{user.name}}</strong>. Progression globale : <strong>{{progress}} %</strong>. Seuil de réussite : {{PASS}} % avec {{MAX}} tentatives par module.
        {% else %}
        Un parcours certifiant complet pour les étudiants et professionnels. Apprenez la syntaxe Python, l'analyse de données et le calcul formel sur une plateforme interactive.
        {% endif %}
      </p>
      <div class="hero-cta">
        <a class="btn btn-lg" href="{{next_step.href if user else '/app'}}">{{next_step.label if user else 'Commencer le cours'}} →</a>
        <a class="btn btn-alt btn-lg" href="{{'#progression' if user else '#modules'}}">{{'Voir ma progression' if user else 'Découvrir le programme'}}</a>
      </div>
      <div class="hero-stats" aria-label="Caractéristiques du programme">
        <span class="hero-stat">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>
          </svg>
          {{total_modules}} Modules
        </span>
        <span class="hero-stat">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="9"></circle><polyline points="12 7 12 12 15.5 14"></polyline>
          </svg>
          {{total_questions}} Questions
        </span>
        <span class="hero-stat">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="12" cy="8" r="5"></circle><path d="M8.5 13.5L7 22l5-3 5 3-1.5-8.5"></path>
          </svg>
          Certificat Officiel ENSET
        </span>
        <span class="hero-stat">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect x="3" y="4" width="18" height="12" rx="2"></rect><path d="M2 20h20"></path>
          </svg>
          100 % en ligne • Pratique
        </span>
      </div>
    </div>

    <div class="code-window" id="hero-code-window" data-code-window aria-label="Exemple de code Python et résultat">
      <div class="code-chrome" aria-hidden="true">
        <div class="code-chrome-dots">
          <span class="traffic-dot red"></span>
          <span class="traffic-dot yellow"></span>
          <span class="traffic-dot green"></span>
        </div>
        <span class="code-status" id="hero-code-status"><span class="code-status-dot"></span><span class="code-status-text">main.py</span></span>
      </div>
      <div class="code-tabs" aria-hidden="true">
        <span class="code-tab">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none">
            <path d="M12 2c-2.8 0-5 1.1-5 3.6v2.5h5v1H5.5C3.5 9.1 2 10.6 2 13s1.2 4 3.4 4H7v-2.4C7 12.6 8.6 11 10.6 11h5.8c1.4 0 2.6-1.1 2.6-2.5V5.6C19 3.1 15.8 2 12 2z" fill="#3776ab"/>
            <circle cx="9.6" cy="5.5" r="0.9" fill="#ffffff"/>
            <path d="M12 22c2.8 0 5-1.1 5-3.6v-2.5h-5v-1h6.5c2 0 3.5-1.5 3.5-3.9s-1.2-4-3.4-4H17v2.4c0 2-1.6 3.6-3.6 3.6H7.6C6.2 13 5 14.1 5 15.5v2.9C5 20.9 8.2 22 12 22z" fill="#ffd43b"/>
            <circle cx="14.4" cy="18.5" r="0.9" fill="#1e293b"/>
          </svg>
          main.py <span class="tab-close">×</span>
        </span>
      </div>
      <pre class="code-body"><code id="hero-code-content"><span class="tok-c"># Formation Python - ENSET Mohammedia</span>

<span class="tok-k">def</span> <span class="tok-f">bienvenue</span><span class="tok-p">(nom):</span>
    <span class="tok-b">print</span><span class="tok-p">(</span><span class="tok-s">f"Bonjour </span><span class="tok-p">{nom}</span><span class="tok-s"> !"</span><span class="tok-p">)</span>
    <span class="tok-b">print</span><span class="tok-p">(</span><span class="tok-s">"Bienvenue dans votre formation Python."</span><span class="tok-p">)</span>

<span class="tok-f">bienvenue</span><span class="tok-p">(</span><span class="tok-s">"Étudiant ENSET"</span><span class="tok-p">)</span></code></pre>
      <pre class="code-terminal"><code id="hero-term-content"><span class="term-prompt">$ python main.py</span>
<span class="term-out">&gt; Bonjour Étudiant ENSET !</span>
<span class="term-out">&gt; Bienvenue dans votre formation Python.</span></code></pre>
    </div>
  </section>

  <!-- MODULES SECTION -->
  <section class="section-block" id="modules">
    <div class="section-heading">
      <h2>Modules du Programme</h2>
      <p>Progression structurée, du débutant à la certification</p>
    </div>
    {% if user and open_attempts %}
    {% for oa in open_attempts %}
    <div class="alert alert-resume">
      <span><strong>Session sauvegardée en cours :</strong> {{oa.title}} ({{oa.answered}}/{{oa.total}} réponses enregistrées)</span>
      <a class="btn btn-sm" href="/u/{{uid}}/quiz/{{oa.id}}">Reprendre le quiz →</a>
    </div>
    {% endfor %}
    {% endif %}
    <div class="modules-grid">
      {% for card in module_cards %}
      <article class="module-card" data-module="{{card.title}} {{card.desc}} {{card.level}}">
        <div class="module-head">
          <div class="module-title-wrap">
            <span class="module-icon">{{module_icon(card.icon)|safe}}</span>
            <h3 class="module-title">{{card.index}}. {{card.title}}</h3>
          </div>
          <span class="badge badge-{{card.badge}}">{{card.level}}</span>
        </div>
        <p class="module-desc">{{card.desc}}</p>
        <div class="meter-row">
          <div class="meter" role="progressbar" aria-valuenow="{{card.pct}}" aria-valuemin="0" aria-valuemax="100" aria-label="Progression {{card.title}}">
            <i style="width:{{card.pct}}%"></i>
          </div>
          <span class="meter-pct">{{card.pct}} %</span>
        </div>
        <div class="module-meta">
          <span class="status-label {{card.status_cls}}">{{card.status_label}}</span>
          <span>• {{card.lesson_count}} leçons</span>
          <span>• {{card.question_count}} questions</span>
          {% if user %}<span>• {{card.tries}}/{{MAX}} tentatives</span>{% endif %}
        </div>
        {% if user and (card.can_lesson or card.can_quiz) %}
        <div class="module-actions">
          {% if card.can_lesson %}
          <a class="btn btn-alt btn-sm" href="/u/{{uid}}/lesson/{{card.mid}}">Lire le cours</a>
          {% endif %}
          {% if card.can_quiz %}
          <form method="post" action="/u/{{uid}}/start/{{card.mid}}" id="start-{{card.mid}}">""" + CSRF + """
            <button type="submit" class="btn btn-sm">{{'Reprendre le quiz' if card.status_raw == 'en cours' else 'Passer le quiz'}}</button>
          </form>
          {% endif %}
        </div>
        {% if card.can_quiz and card.status_raw == 'ouvert' %}
        <details class="seed-details">
          <summary>Code d'examen personnalisé (facultatif)</summary>
          <input class="input" name="seed" form="start-{{card.mid}}" placeholder="Ex. EXAM-2026">
        </details>
        {% endif %}
        {% elif user and card.status_raw == 'verrouillé' and card.requires_title %}
        <div class="module-meta" style="margin-top:10px">Prérequis : valider « {{card.requires_title}} »</div>
        {% endif %}
      </article>
      {% endfor %}
      <div class="empty-state" id="modules-empty" hidden>
        Aucun module ne correspond à votre recherche.
      </div>
    </div>
  </section>

  <!-- CERTIFICATE GENERATOR SECTION -->
  <section class="section-block" id="certificat">
    <div class="section-heading">
      <h2>Générateur de Certificat</h2>
      <p>Obtenez votre attestation officielle de l'ENSET Mohammedia</p>
    </div>
    <div class="cert-grid">
      <div class="panel-card">
        <h3>Générer votre certificat</h3>
        <div class="form-grid-2">
          <div class="field">
            <label for="cert-name">Nom complet</label>
            <input class="input" id="cert-name" type="text" value="{{cert_default_name}}" placeholder="Attribué depuis votre compte" readonly aria-describedby="cert-lock-hint">
          </div>
          <div class="field">
            <label for="cert-date">Date d'obtention</label>
            <input class="input" id="cert-date" type="text" value="{{cert_default_date}}" placeholder="Attribuée à la délivrance" readonly aria-describedby="cert-lock-hint">
          </div>
        </div>
        <p class="field-hint" id="cert-lock-hint">Le nom vient de votre compte et la date est fixée à la délivrance.</p>
        <div class="field">
          <label for="cert-track">Parcours certifié</label>
          <select class="input" id="cert-track">
            {% for tr in cert_tracks %}
            <option value="{{tr.value}}"
                    data-subtitle="{{tr.subtitle}}"
                    data-desc="{{tr.desc}}"
                    data-cert-id="{{tr.cert_id}}"
                    data-href="{{tr.href}}"
                    data-locked="{{tr.locked}}"
                    data-date="{{tr.date}}"
                    data-button="{{tr.button}}"
                    data-lock-reason="{{tr.lock_reason}}"
                    data-note="{{tr.note}}">{{tr.label}}</option>
            {% endfor %}
          </select>
        </div>
        {% set cert_unlocked = cert_tracks[0].locked == '0' %}
        <a class="btn btn-lg btn-block{{' is-locked' if user and not cert_unlocked else ''}}" id="cert-download-btn" data-authenticated="{{'1' if user else '0'}}" {% if cert_unlocked or not user %}href="{{cert_tracks[0].href}}" aria-disabled="false"{% else %}aria-disabled="true" tabindex="-1"{% endif %}>
          <svg id="cert-btn-icon-dl" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"{% if not cert_unlocked %} hidden{% endif %}>
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
            <polyline points="7 10 12 15 17 10"></polyline>
            <line x1="12" y1="15" x2="12" y2="3"></line>
          </svg>
          <svg id="cert-btn-icon-lock" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"{% if not user or cert_unlocked %} hidden{% endif %}>
            <rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>
            <path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
          </svg>
          <span id="cert-btn-label">{{cert_tracks[0].button}}</span>
          <svg id="cert-btn-icon-go" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"{% if user or cert_unlocked %} hidden{% endif %}>
            <line x1="5" y1="12" x2="19" y2="12"></line>
            <polyline points="12 5 19 12 12 19"></polyline>
          </svg>
        </a>
        <p class="cert-note" id="cert-status-note">{{cert_tracks[0].note}}</p>
        {% if user %}
        <div class="cert-extras">
          {% for mc in cert_module_links %}
          <a class="btn btn-alt btn-sm" href="{{mc.href}}">Attestation : {{mc.title}}</a>
          {% endfor %}
          <a class="btn btn-alt btn-sm" href="/u/{{uid}}/bilan.csv">Relevé de notes (CSV)</a>
          <button type="button" class="btn btn-alt btn-sm" data-user-detail="/u/{{uid}}/detail">Bilan détaillé</button>
        </div>
        {% endif %}
      </div>

      <div class="panel-card">
        <h3>Aperçu de votre certificat</h3>
        <div class="cert-preview-well{{' is-locked' if not cert_unlocked else ''}}" id="cert-preview-well" data-any-unlocked="{{'1' if cert_any_unlocked else '0'}}"{% if cert_any_unlocked %} data-real-name="{{cert_default_name|upper}}"{% endif %}>
          <div class="cert-paper{{' is-locked' if not cert_unlocked else ''}}" id="cert-paper" aria-label="Aperçu du certificat officiel ENSET">
            <div class="cert-paper-inner">
              """ + CORNER_FLOURISH_SVG.format(pos="tl") + CORNER_FLOURISH_SVG.format(pos="tr") + CORNER_FLOURISH_SVG.format(pos="bl") + CORNER_FLOURISH_SVG.format(pos="br") + """
              <div class="cert-logo-mini">
                {% if logo %}<img src="{{logo_light}}" alt="ENSET Mohammedia">{% else %}<span class="mini-uh2">UH2</span><span class="mini-enset">ENSET</span>{% endif %}
              </div>
              <h4 class="cert-paper-title">CERTIFICAT DE RÉUSSITE</h4>
              <div class="cert-paper-sub" id="cert-preview-track">{{cert_tracks[0].subtitle}}</div>
              <p class="cert-paper-award">Décerné à</p>
              <div class="cert-paper-name" id="cert-preview-name">{{cert_default_name|upper if cert_unlocked else '•••••••• ••••••••'}}</div>
              <p class="cert-paper-text" id="cert-preview-desc">{{cert_tracks[0].desc}}</p>
              <div class="cert-paper-date" id="cert-preview-date">{{cert_tracks[0].date if cert_unlocked else 'NON DÉLIVRÉ'}}</div>
              {% if cert_any_unlocked %}
              <div class="cert-paper-foot" id="cert-preview-foot"{% if not cert_unlocked %} hidden{% endif %}>
                <div class="cert-sign"><strong>La Direction</strong>ENSET Mohammedia</div>
                """ + SEAL_SVG + """
                <div class="cert-sign"><strong>Le Responsable</strong>Formation Python</div>
              </div>
              {% endif %}
              <div class="cert-id-line" id="cert-preview-id">{{cert_tracks[0].cert_id}}</div>
            </div>
            <div class="cert-watermark" id="cert-watermark" aria-hidden="true"{% if cert_unlocked %} hidden{% endif %}>
              <span>SPÉCIMEN · NON VALIDE</span>
              <span>SPÉCIMEN · NON VALIDE</span>
              <span>SPÉCIMEN · NON VALIDE</span>
              <span>SPÉCIMEN · NON VALIDE</span>
              <span>SPÉCIMEN · NON VALIDE</span>
              <span>SPÉCIMEN · NON VALIDE</span>
            </div>
          </div>
          <div class="cert-lock-overlay" id="cert-lock-overlay"{% if cert_unlocked %} hidden{% endif %}>
            <div class="cert-lock-badge-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>
                <path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
              </svg>
            </div>
            <strong>Certificat verrouillé</strong>
            <p id="cert-lock-reason">{{cert_tracks[0].lock_reason}}</p>
            {% if user %}<span class="badge badge-neutral">{{cert_passed_count}} / {{cert_total_modules}} modules validés</span>{% endif %}
          </div>
        </div>
      </div>
    </div>
  </section>

  {% if user %}
  <!-- LEARNER PROGRESSION -->
  <section class="section-block" id="progression">
    <div class="section-heading">
      <h2>Ma progression</h2>
      <p>Synthèse cumulée de vos compétences et historique de vos tentatives</p>
    </div>
    <div class="two-col">
      <div class="panel-card">
        <h3>Compétences évaluées</h3>
        {% for sk in skills %}
        <div class="skill-row">
          <div class="skill-head">
            <strong>{{sk.name}}</strong>
            <small>{{sk.pct}} % · {{sk.label}}</small>
          </div>
          <div class="meter"><i style="width:{{sk.pct}}%"></i></div>
        </div>
        {% else %}
        <p style="margin:0;color:var(--mute)">Passez un quiz pour visualiser la maîtrise de vos compétences.</p>
        {% endfor %}
      </div>

      <div class="panel-card">
        <h3>Historique des tentatives</h3>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>Module</th><th>Score</th><th>Correction</th></tr>
            </thead>
            <tbody>
              {% for a in done|reverse %}
              <tr>
                <td><strong>{{modules[a.module].title}}</strong><br><small style="color:var(--mute)">{{a.date}}</small></td>
                <td><span class="badge {{'badge-ok' if a.passed else 'badge-warn'}}">{{a.score|num}} %</span></td>
                <td><a class="table-link" href="/u/{{uid}}/review/{{a.id}}" aria-label="Voir la correction : {{modules[a.module].title}}">Voir</a></td>
              </tr>
              {% else %}
              <tr><td colspan="3" style="color:var(--mute)">Aucun résultat enregistré.</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </section>
  {% endif %}
{% endif %}
</main>""" + FOOT
