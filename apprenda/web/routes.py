"""Web routes, access control (CSRF/RBAC), error handlers, and page views."""
import secrets
import uuid
from urllib.parse import urlsplit

from flask import Response, abort, g, jsonify, redirect, render_template_string, request, session, url_for
from apprenda import config, core, database, symbolic, verification
from apprenda.web.design import (
    BRAND_LOGO_SVG,
    CSRF,
    FOOT,
    HEAD,
    PAGE,
    build_cert_context,
    build_module_cards,
)

AUTH = "{% set page_title = 'Créer un compte' if register else 'Connexion' %}" + HEAD + """<main id="contenu" class="page-main page-auth">
  <div class="auth-card">
    <div class="auth-header">
      <div class="auth-logo">{% if logo %}<img class="brand-logo-img brand-logo-light" src="{{logo_light}}" alt="ENSET Mohammedia"><img class="brand-logo-img brand-logo-dark" src="{{logo_dark}}" alt="ENSET Mohammedia">{% else %}""" + BRAND_LOGO_SVG + """{% endif %}</div>
      <h1>{{'Créer un compte' if register else 'Connexion'}}</h1>
      <p>{{'Rejoignez la plateforme de formation Python ENSET Mohammedia.' if register else 'Accédez à vos cours, quiz et certificats officiels.'}}</p>
    </div>
    {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
    {% if message %}<div class="alert alert-ok" role="status"><span>{{message}}</span></div>{% endif %}
    <form method="post">""" + CSRF + """
      {% if register %}
      <div class="field">
        <label for="auth-name">Nom complet</label>
        <input class="input" id="auth-name" name="name" maxlength="80" autocomplete="name" placeholder="Ex. Mohamed Amine" value="{{form.get('name', '') if form else ''}}" required>
      </div>
      {% endif %}
      <div class="field">
        <label for="auth-email">Adresse e-mail</label>
        <input class="input" id="auth-email" name="email" maxlength="254" type="email" autocomplete="{{'email' if register else 'username'}}" placeholder="nom@exemple.com" value="{{form.get('email', '') if form else ''}}" required>
      </div>
      <div class="field">
        <label for="auth-password">Mot de passe</label>
        <input class="input" id="auth-password" name="password" type="password" {% if register %}minlength="8" maxlength="128" autocomplete="new-password" placeholder="Minimum 8 caractères"{% else %}autocomplete="current-password" placeholder="Votre mot de passe"{% endif %} required>
      </div>
      {% if not register %}<p class="auth-forgot"><a href="/forgot">Mot de passe oublié ?</a></p>{% endif %}
      <button type="submit" class="btn btn-lg btn-block" style="margin-top:6px">{{'Créer mon compte' if register else 'Se connecter'}}</button>
    </form>
    <p class="auth-switch">
      {% if register %}Déjà inscrit ? <a href="/login">Se connecter</a>{% else %}Nouveau ici ? <a href="/register">Créer un compte</a>{% endif %}
    </p>
  </div>
</main>""" + FOOT

CONFIRM = "{% set page_title = 'Vérification' %}" + HEAD + """<main id="contenu" class="page-main page-auth">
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

FORGOT = "{% set page_title = 'Mot de passe oublié' %}" + HEAD + """<main id="contenu" class="page-main page-auth">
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
        <input class="input" id="reset-password" name="password" type="password" minlength="8" maxlength="128" autocomplete="new-password" placeholder="Minimum 8 caractères" required>
      </div>
      {% else %}
      <div class="field">
        <label for="forgot-email">Adresse e-mail</label>
        <input class="input" id="forgot-email" name="email" type="email" autocomplete="email" placeholder="nom@exemple.com" value="{{form.get('email', '') if form else ''}}" required>
      </div>
      {% endif %}
      <button type="submit" class="btn btn-lg btn-block">{{'Changer le mot de passe' if step == 2 else 'Recevoir le code'}}</button>
    </form>
    <p class="auth-switch"><a href="/login">Retour à la connexion</a>{% if step == 2 %} • <a href="/forgot">Demander un nouveau code</a>{% endif %}</p>
  </div>
</main>""" + FOOT

ACCOUNT = "{% set page_title = 'Mon compte' %}" + HEAD + """<main id="contenu" class="page-main page-narrow">
  <h1 class="mail-title account-title">Mon compte</h1>
  {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
  {% if message %}<div class="alert alert-ok" role="status"><span>{{message}}</span></div>{% endif %}
  <section class="panel-card account-card">
    <h3>Informations</h3>
    <dl class="account-list">
      <div><dt>Nom</dt><dd>{{g.me.name}}</dd></div>
      <div><dt>E-mail</dt><dd>{{g.me.email}}</dd></div>
      <div><dt>Rôle</dt><dd>{{'Administrateur' if g.me.role == 'admin' else 'Apprenant'}}</dd></div>
    </dl>
    {% if g.me.role != 'admin' %}<p class="field-hint account-hint">Ce nom figure sur vos certificats. Une erreur ? <a class="table-link" href="/messages/nouveau">Écrivez à l'administration</a>.</p>{% endif %}
  </section>
  <section class="panel-card account-card">
    <h3>Changer le mot de passe</h3>
    <form method="post">""" + CSRF + """
      <input type="hidden" name="username" value="{{g.me.email}}" autocomplete="username">
      <div class="field">
        <label for="acc-current">Mot de passe actuel</label>
        <input class="input" id="acc-current" name="current" type="password" autocomplete="current-password" required>
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label for="acc-new">Nouveau mot de passe</label>
          <input class="input" id="acc-new" name="password" type="password" minlength="8" maxlength="128" autocomplete="new-password" placeholder="Minimum 8 caractères" required>
        </div>
        <div class="field">
          <label for="acc-confirm">Confirmer le nouveau mot de passe</label>
          <input class="input" id="acc-confirm" name="confirm" type="password" minlength="8" maxlength="128" autocomplete="new-password" required>
        </div>
      </div>
      <button type="submit" class="btn">Changer le mot de passe</button>
    </form>
  </section>
</main>""" + FOOT

ADMIN = "{% set page_title = 'Administration' %}" + HEAD + """<main id="contenu" class="page-main page-admin">
  <div class="admin-hero-bar">
    <div class="admin-hero-copy">
      <span class="admin-eyebrow">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M2 12h3l2-6 4 12 3-8 2 2h6"></path>
        </svg>
        Espace
      </span>
      <h1>Espace Administrateur</h1>
      <p>Voici un aperçu rapide de l'activité sur votre plateforme.</p>
    </div>
    <div class="admin-hero-actions">
      <a class="btn btn-alt" href="/admin/bilan">Voir le bilan</a>
      <a class="btn" href="/messages/nouveau">Écrire un message</a>
    </div>
  </div>

  {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
  {% if message %}<div class="alert alert-ok" role="status"><span>{{message}}</span></div>{% endif %}

  <div class="admin-kpi-strip" role="region" aria-label="Indicateurs clés">
    <div class="admin-kpi-item">
      <span class="admin-kpi-icon kpi-blue" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="currentColor"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5s-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>
      </span>
      <div class="admin-kpi-body">
        <strong>{{stats.total_learners}}</strong>
        <div class="admin-kpi-meta"><span>Apprenants</span><em class="kpi-trend">{{stats.total_attempts}} essais</em></div>
      </div>
    </div>

    <div class="admin-kpi-item">
      <span class="admin-kpi-icon kpi-purple" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="currentColor"><path d="M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94A5.01 5.01 0 0 0 11 15.9V19H7v2h10v-2h-4v-3.1a5.01 5.01 0 0 0 3.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2zM5 8V7h2v3.82C5.84 10.4 5 9.3 5 8zm14 0c0 1.3-.84 2.4-2 2.82V7h2v1z"/></svg>
      </span>
      <div class="admin-kpi-body">
        <strong>{{stats.pass_rate}} %</strong>
        <div class="admin-kpi-meta"><span>Taux de réussite</span><em class="kpi-trend">{{stats.completed_attempts}} terminés</em></div>
      </div>
    </div>

    <div class="admin-kpi-item">
      <span class="admin-kpi-icon kpi-green" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 17.27 18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z"/></svg>
      </span>
      <div class="admin-kpi-body">
        <strong>{{stats.avg_score|num}} %</strong>
        <div class="admin-kpi-meta"><span>Score moyen</span><em class="kpi-trend">{{stats.certified_rate}} % certifiés</em></div>
      </div>
    </div>

    <div class="admin-kpi-item">
      <span class="admin-kpi-icon kpi-amber" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="currentColor"><path d="M17 3H7c-1.1 0-2 .9-2 2v16l7-3 7 3V5c0-1.1-.9-2-2-2zm-5 9.5a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5z"/></svg>
      </span>
      <div class="admin-kpi-body">
        <strong>{{stats.certified_count}}</strong>
        <div class="admin-kpi-meta"><span>Certificats délivrés</span><em class="kpi-trend">{{outbox_count}} en attente</em></div>
      </div>
    </div>
  </div>

  <div class="admin-bento-grid">
    <div class="panel-card admin-chart-card" id="admin-perf-chart" data-timeline='{{stats.timeline | tojson}}'>
      <div class="admin-chart-head">
        <div class="admin-chart-title-wrap">
          <span class="admin-chart-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="22 7 13.5 15.5 8.5 10.5 2 17"></polyline>
              <polyline points="16 7 22 7 22 13"></polyline>
            </svg>
          </span>
          <div>
            <h3>Évolution des performances</h3>
            <p id="admin-chart-subtitle">{{stats.timeline['6m'].subtitle}}</p>
          </div>
        </div>
        <div class="admin-period-tabs" role="group" aria-label="Période">
          <button type="button" class="admin-period-btn active" data-period="6m" aria-pressed="true">6 mois</button>
          <button type="button" class="admin-period-btn" data-period="1y" aria-pressed="false">1 an</button>
          <button type="button" class="admin-period-btn" data-period="all" aria-pressed="false">Tout</button>
        </div>
      </div>
      <div class="admin-chart-stage">
        <svg id="admin-perf-svg" viewBox="0 0 600 220" role="img" aria-label="Graphique d'évolution des performances"></svg>
      </div>
    </div>

    <div class="panel-card admin-donut-card">
      <div class="admin-donut-wrap">
        <svg class="admin-donut-svg" viewBox="0 0 140 140" aria-label="Performance moyenne {{stats.avg_score|num}} %">
          <circle class="admin-donut-track" cx="70" cy="70" r="54" fill="none" stroke-width="14"></circle>
          {% for seg in stats.donut_segments %}
          <circle cx="70" cy="70" r="54" fill="none" stroke="{{seg.color}}" stroke-width="14"
                  stroke-dasharray="{{seg.dash}}" stroke-dashoffset="{{seg.offset}}" transform="rotate(-90 70 70)"></circle>
          {% endfor %}
        </svg>
        <div class="admin-donut-center">
          <strong>{{stats.avg_score|num}} %</strong>
          <span>Performance<br>moyenne</span>
        </div>
      </div>
      <ul class="admin-donut-legend">
        {% for seg in stats.donut_segments %}
        <li>
          <span class="admin-legend-name"><i style="background:{{seg.color}}"></i>{{seg.title}}</span>
          <strong>{{seg.avg_score|num}} %</strong>
        </li>
        {% endfor %}
      </ul>
    </div>
  </div>

  <div class="panel-card admin-activity-card">
    <div class="admin-activity-head">
      <div class="admin-activity-title">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="10"></circle>
          <polyline points="12 6 12 12 16 14"></polyline>
        </svg>
        <h3>Activité récente</h3>
      </div>
      <a class="admin-activity-more" href="/admin/bilan">Voir le bilan →</a>
    </div>
    <ul class="admin-activity-list">
      {% for ev in stats.recent_activity %}
      <li class="admin-activity-row">
        <span class="admin-activity-dot {{'dot-cert' if ev.kind == 'cert' else 'dot-quiz' if ev.kind == 'quiz' else 'dot-try' if ev.kind == 'try' else 'dot-user'}}" aria-hidden="true">
          {% if ev.kind == 'cert' %}
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>
          {% elif ev.kind == 'quiz' %}
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2l3 7h7l-5.5 4.5L18 21l-6-4-6 4 1.5-7.5L2 9h7z"></path></svg>
          {% elif ev.kind == 'try' %}
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"></path><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"></path></svg>
          {% else %}
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><line x1="19" y1="8" x2="19" y2="14"></line><line x1="22" y1="11" x2="16" y2="11"></line></svg>
          {% endif %}
        </span>
        <span class="admin-activity-text">{{ev.title}}</span>
        <span class="admin-activity-time">{{ev.date}}</span>
      </li>
      {% else %}
      <li class="admin-activity-row"><span class="admin-activity-text" style="color:var(--mute)">Aucune activité enregistrée pour le moment.</span></li>
      {% endfor %}
    </ul>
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
            <small>{{ms.passed_users}}/{{stats.total_learners}} validés ({{ms.pass_rate}} %) · moy. {{ms.avg_score|num}} % · {{ms.attempts}} tentatives</small>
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
          <form method="post" action="/admin/module/{{m}}/certify" data-confirm="Générer les attestations du module « {{info.title}} » et les envoyer par e-mail aux apprenants qui l'ont validé ?">""" + CSRF + """
            <button type="submit" class="btn btn-sm">Générer et envoyer</button>
          </form>
        </div>
      </div>
      {% endfor %}
    </div>
  </section>

  <section class="section-block" id="apprenants">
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
                <div class="meter-row" style="margin:0"><div class="meter"><i style="width:{{ls.progress_pct}}%"></i></div><span class="meter-pct">{{ls.progress_pct}} %</span></div>
              </td>
              <td>{% if ls.avg_score is not none %}<span class="badge {{'badge-ok' if ls.avg_score >= 70 else 'badge-warn'}}">{{ls.avg_score|num}} %</span>{% else %}<small style="color:var(--mute)">—</small>{% endif %}</td>
              <td>{{u.attempts|length}}</td>
              <td>
                {% if u.cert %}<a class="badge badge-ok" href="/u/{{k}}/certificat.pdf" style="margin:2px">Certificat final</a>{% endif %}
                {% for m in (u.module_certs or {}) %}<a class="badge badge-neutral" href="/u/{{k}}/certificat/{{m}}.pdf" style="margin:2px">{{modules[m].title}}</a>{% endfor %}
              </td>
              <td>
                <div class="actions-cell">
                  <a class="btn btn-alt btn-sm" href="/u/{{k}}/bilan.csv" title="Télécharger le relevé tableur">Relevé</a>
                  <button type="button" class="btn btn-alt btn-sm" data-user-detail="/u/{{k}}/detail" title="Afficher les détails de l'apprenant">Détail</button>
                  <button type="button" class="btn btn-alt btn-sm" data-edit-user="/admin/{{k}}/edit" data-user-name="{{u.name}}" data-user-email="{{u.email}}" title="Modifier le nom ou l'e-mail de {{u.name}}">Modifier</button>
                  <a class="btn btn-alt btn-sm" href="/messages/nouveau?to={{k}}" title="Écrire à {{u.name}}">Message</a>
                  <form method="post" action="/admin/{{k}}/reset" data-confirm="Réinitialiser les tentatives de {{u.name}} ? Ses résultats seront effacés définitivement." data-confirm-danger>""" + CSRF + """<button type="submit" class="btn btn-alt btn-sm">Réinitialiser</button></form>
                  <form method="post" action="/admin/{{k}}/delete" data-confirm="Supprimer le compte de {{u.name}} ? Cette action est irréversible." data-confirm-danger>""" + CSRF + """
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
        <div class="field" style="margin:0"><label for="new-name">Nom</label><input class="input" id="new-name" name="name" placeholder="Nom complet" value="{{form.get('name', '') if form else ''}}" required></div>
        <div class="field" style="margin:0"><label for="new-email">E-mail</label><input class="input" id="new-email" name="email" type="email" placeholder="nom@exemple.com" value="{{form.get('email', '') if form else ''}}" required></div>
        <div class="field" style="margin:0"><label for="new-pwd">Mot de passe</label><input class="input" id="new-pwd" name="password" type="password" minlength="8" autocomplete="new-password" placeholder="8 caractères min." required></div>
        <div class="field" style="margin:0"><label for="new-role">Rôle</label><select class="input" id="new-role" name="role"><option value="user">Apprenant</option><option value="admin" {{'selected' if form and form.get('role') == 'admin'}}>Administrateur</option></select></div>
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

  <div class="modal-backdrop" id="modal-edit-user" data-modal hidden role="dialog" aria-modal="true" aria-labelledby="title-edit-user">
    <div class="modal-dialog">
      <div class="modal-head">
        <h3 id="title-edit-user">Modifier l'apprenant</h3>
        <button type="button" class="icon-btn" data-modal-close aria-label="Fermer">✕</button>
      </div>
      <form method="post" id="edit-user-form">""" + CSRF + """
        <div class="modal-body">
          <div class="field">
            <label for="edit-user-name">Nom complet</label>
            <input class="input" id="edit-user-name" name="name" maxlength="80" autocomplete="off" required>
            <p class="field-hint">En lettres latines, tel qu'il apparaîtra sur les certificats.</p>
          </div>
          <div class="field" style="margin-bottom:0">
            <label for="edit-user-email">Adresse e-mail</label>
            <input class="input" id="edit-user-email" name="email" type="email" maxlength="254" autocomplete="off" required>
          </div>
        </div>
        <div class="modal-foot">
          <button type="button" class="btn btn-alt btn-sm" data-modal-close>Annuler</button>
          <button type="submit" class="btn btn-sm">Enregistrer</button>
        </div>
      </form>
    </div>
  </div>
</main>""" + FOOT

ADMIN_BILAN = "{% set page_title = 'Bilan' %}" + HEAD + """<main id="contenu" class="page-main page-admin">
  <a class="back-link" href="/admin">← Retour à l'espace administrateur</a>
  <div class="admin-hero-bar">
    <div class="admin-hero-copy">
      <span class="admin-eyebrow">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
          <polyline points="14 2 14 8 20 8"></polyline>
          <line x1="16" y1="13" x2="8" y2="13"></line>
          <line x1="16" y1="17" x2="8" y2="17"></line>
        </svg>
        Bilan global
      </span>
      <h1>Bilan de la cohorte</h1>
      <p>Consultez les résultats détaillés de tous les apprenants, filtrez par statut de validation et exportez au format CSV.</p>
    </div>
    <div class="admin-hero-actions">
      <a class="btn btn-alt" id="bilan-export-all" href="/admin/bilan-global.csv">Exporter tout (CSV)</a>
      <a class="btn" id="bilan-export-filtered" href="/admin/bilan-global.csv">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
          <polyline points="7 10 12 15 17 10"></polyline>
          <line x1="12" y1="15" x2="12" y2="3"></line>
        </svg>
        <span id="bilan-export-label">Exporter la sélection (CSV)</span>
      </a>
    </div>
  </div>

  <div class="panel-card bilan-toolbar-card">
    <div class="bilan-filter-pills" role="group" aria-label="Filtrer par statut">
      <button type="button" class="bilan-pill {{'active' if status_filter == 'all'}}" data-bilan-status="all">Tous <span class="bilan-pill-count">{{counts.all}}</span></button>
      <button type="button" class="bilan-pill {{'active' if status_filter == 'validated'}}" data-bilan-status="validated">Validés <span class="bilan-pill-count">{{counts.validated}}</span></button>
      <button type="button" class="bilan-pill {{'active' if status_filter == 'in_progress'}}" data-bilan-status="in_progress">En cours <span class="bilan-pill-count">{{counts.in_progress}}</span></button>
      <button type="button" class="bilan-pill {{'active' if status_filter == 'failed'}}" data-bilan-status="failed">Non validés <span class="bilan-pill-count">{{counts.failed}}</span></button>
      <button type="button" class="bilan-pill {{'active' if status_filter == 'not_started'}}" data-bilan-status="not_started">Non commencés <span class="bilan-pill-count">{{counts.not_started}}</span></button>
    </div>
    <div class="bilan-controls">
      <select class="input bilan-select" id="bilan-module-filter" aria-label="Filtrer par module">
        <option value="all">Tous les modules</option>
        {% for mid, mod in modules.items() %}
        <optgroup label="{{mod.title}}">
          <option value="{{mid}}:passed" {{'selected' if module_filter == mid ~ ':passed'}}>{{mod.title}} — Validé</option>
          <option value="{{mid}}:not_passed" {{'selected' if module_filter == mid ~ ':not_passed'}}>{{mod.title}} — Non validé / Incomplet</option>
          <option value="{{mid}}:failed" {{'selected' if module_filter == mid ~ ':failed'}}>{{mod.title}} — Échoué</option>
          <option value="{{mid}}:none" {{'selected' if module_filter == mid ~ ':none'}}>{{mod.title}} — Non commencé</option>
        </optgroup>
        {% endfor %}
      </select>
      <input type="search" class="input bilan-search" id="bilan-search-input" value="{{query}}" placeholder="Rechercher un apprenant (nom ou e-mail)..." aria-label="Rechercher un apprenant">
      <span class="bilan-showing" id="bilan-showing-count">{{rows|length}} / {{counts.all}} affichés</span>
    </div>
  </div>

  <div class="panel-card">
    <div class="table-wrap">
      <table class="data-table" id="bilan-table">
        <thead>
          <tr>
            <th>Apprenant</th>
            <th>Statut</th>
            {% for mid, mod in modules.items() %}
            <th>{{mod.title}}</th>
            {% endfor %}
            <th>Progression</th>
            <th>Moyenne</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {% for r in rows %}
          <tr data-bilan-row
              data-status="{{r.status_key}}"
              data-search="{{(r.name ~ ' ' ~ r.email)|lower}}"
              {% for mid in modules %}data-mod-{{mid}}="{{r.mod_states[mid].key}}" {% endfor %}>
            <td>
              <a href="/u/{{r.uid}}" style="color:var(--brand-text);font-weight:600">{{r.name}}</a><br>
              <small style="color:var(--mute)">{{r.email}}</small>
            </td>
            <td>
              <span class="badge {{'badge-ok' if r.status_key == 'validated' else 'badge-bases' if r.status_key == 'in_progress' else 'badge-err' if r.status_key == 'failed' else 'badge-neutral'}}">{{r.status_label}}</span>
            </td>
            {% for mid in modules %}
            {% set ms = r.mod_states[mid] %}
            <td>
              <span class="badge badge-{{ms.badge}}">{{(ms.best_score|num) ~ ' %' if ms.key in ('passed', 'failed') and ms.best_score is not none else ms.label}}</span>
            </td>
            {% endfor %}
            <td style="min-width:120px">
              <div class="meter-row" style="margin:0"><div class="meter"><i style="width:{{r.progress_pct}}%"></i></div><span class="meter-pct">{{r.progress_pct}} %</span></div>
            </td>
            <td>
              {% if r.avg_score is not none %}<span class="badge {{'badge-ok' if r.avg_score >= 70 else 'badge-warn'}}">{{r.avg_score|num}} %</span>{% else %}<small style="color:var(--mute)">—</small>{% endif %}
            </td>
            <td>
              <div class="actions-cell">
                <button type="button" class="btn btn-alt btn-sm" data-user-detail="/u/{{r.uid}}/detail">Détail</button>
                <a class="btn btn-alt btn-sm" href="/u/{{r.uid}}/bilan.csv" title="Exporter le relevé individuel CSV">CSV</a>
              </div>
            </td>
          </tr>
          {% else %}
          <tr id="bilan-empty-initial"><td colspan="{{modules|length + 5}}" style="color:var(--mute)">Aucun apprenant enregistré.</td></tr>
          {% endfor %}
          <tr id="bilan-empty-filter" hidden><td colspan="{{modules|length + 5}}" style="color:var(--mute);text-align:center;padding:24px">Aucun apprenant ne correspond aux filtres sélectionnés.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</main>""" + FOOT

SYMPY_PAGE = "{% set page_title = 'Calcul formel' %}" + HEAD + """<main id="contenu" class="page-main page-narrow" style="max-width:740px">
  <a class="back-link" href="/u/{{uid}}">← Retour à l'espace</a>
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

ERROR_PAGE = "{% set page_title = title %}" + HEAD + """<main id="contenu" class="page-main page-auth">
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


def _next_step(uid, user, cards, open_attempts, is_admin):
    if is_admin:
        return {"href": "#modules", "label": "Voir les modules"}
    playable = {c["mid"] for c in cards if c["can_quiz"]}
    for oa in open_attempts:
        if oa["module"] in playable:
            return {"href": f"/u/{uid}/quiz/{oa['id']}", "label": "Reprendre le quiz"}
    if user.get("cert"):
        return {"href": "#certificat", "label": "Voir mon certificat"}
    for card in cards:
        if card["can_quiz"]:
            label = "Continuer le cours" if user["attempts"] else "Commencer le cours"
            return {"href": f"/u/{uid}/lesson/{card['mid']}", "label": label}
    return {"href": "#modules", "label": "Voir les modules"}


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
    next_step = _next_step(uid, user, cards, open_attempts, is_admin)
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
        next_step=next_step,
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


CSP = "; ".join((
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data: blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
))
RETURN_ENDPOINTS = {
    "inbox", "conversation", "compose", "sent_batch", "account", "dashboard", "lesson", "quiz", "review",
    "sympy_lab", "admin", "admin_bilan",
}


def register_routes(app):
    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if config.cookie_secure():
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        if request.endpoint == "static":
            if "v" in request.args and response.status_code == 200:
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif session.get("uid"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.errorhandler(400)
    def handle_400(_err):
        return render_template_string(
            ERROR_PAGE,
            code=400,
            title="Session expirée",
            desc="Votre session a expiré ou le formulaire n'est plus valide. Rechargez la page puis réessayez.",
            active_nav="",
        ), 400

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

    @app.errorhandler(405)
    def handle_405(err):
        body = render_template_string(
            ERROR_PAGE,
            code=405,
            title="Action impossible",
            desc="Cette adresse ne s'ouvre pas directement. Revenez à l'accueil et utilisez les boutons de la page.",
            active_nav="",
        )
        return body, 405, {"Allow": ", ".join(err.valid_methods or ())}

    @app.errorhandler(413)
    def handle_413(_err):
        return render_template_string(
            ERROR_PAGE,
            code=413,
            title="Fichiers trop volumineux",
            desc="Les pièces jointes dépassent la taille autorisée. Revenez en arrière et retirez un fichier.",
            active_nav="",
        ), 413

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
        if request.endpoint is not None or session.get("uid"):
            g.db = core.load()
            g.me = g.db["users"].get(session.get("uid"))
            if g.me and session.get("stamp") != core.password_stamp(g.me):
                g.me = None
                session.pop("uid", None)
        if request.method == "POST":
            sent_csrf = request.form.get("csrf", "").encode()
            expected_csrf = session["csrf"].encode()
            if not secrets.compare_digest(sent_csrf, expected_csrf):
                abort(400)
        if request.endpoint is None:
            return
        if request.endpoint in ("signin", "register", "confirm_email", "forgot", "reset_password", "home"):
            return
        if not g.me:
            if request.method == "GET" and request.endpoint in RETURN_ENDPOINTS:
                session["next"] = request.full_path.rstrip("?")
            return redirect(url_for("signin"))
        uid = (request.view_args or {}).get("uid")
        is_admin = g.me["role"] == "admin"
        if request.path.startswith("/admin") and not is_admin:
            abort(403)
        if uid and uid != session["uid"] and not is_admin:
            abort(403)
        if is_admin and request.endpoint in ("begin", "quiz"):
            abort(403)

    def return_path(uid, user):
        target = session.get("next") or ""
        path = urlsplit(target).path
        if user["role"] == "admin":
            allowed = ("/admin", "/messages", "/compte", "/u/")
        else:
            allowed = (f"/u/{uid}", "/messages", "/compte")
        matches = any(path == a.rstrip("/") or path.startswith(a.rstrip("/") + "/") for a in allowed)
        return target if matches and not target.startswith("//") else "/app"

    def open_session(uid):
        user = core.load()["users"][uid]
        target = return_path(uid, user)
        session.clear()
        session["uid"] = uid
        session["stamp"] = core.password_stamp(user)
        return redirect(target)

    @app.route("/login", methods=["GET", "POST"])
    def signin():
        if request.method == "GET" and g.me:
            return redirect("/app")
        error = None
        if request.method == "POST":
            email = request.form.get("email", "")
            password = request.form.get("password", "")
            ip = request.remote_addr or ""

            def _locked_response(wait_seconds):
                mins = max(1, (wait_seconds + 59) // 60)
                msg = f"Trop de tentatives de connexion. Réessayez dans {mins} minute{'s' if mins > 1 else ''}."
                body = render_template_string(
                    AUTH,
                    register=False,
                    error=msg,
                    message=None,
                    form=request.form,
                    active_nav="",
                )
                resp = Response(body, status=429)
                resp.headers["Retry-After"] = str(wait_seconds)
                return resp

            wait = core.login_retry_after(email, ip)
            if wait > 0:
                return _locked_response(wait)
            uid = core.login(email, password)
            if uid:
                core.clear_login_failures(email, ip)
                return open_session(uid)
            remaining = core.record_login_failure(email, ip)
            if remaining == 0:
                wait = core.login_retry_after(email, ip) or core.LOGIN_WINDOW
                return _locked_response(wait)
            error = f"E-mail ou mot de passe incorrect. Il vous reste {remaining} tentative{'s' if remaining > 1 else ''}."
        return render_template_string(
            AUTH,
            register=False,
            error=error,
            message=session.pop("message", None),
            form=request.form,
            active_nav="",
        )

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "GET" and g.me:
            return redirect("/app")
        error = None
        if request.method == "POST":
            fields = [request.form.get(k, "") for k in ("name", "email", "password")]
            try:
                if core.smtp_source():
                    core.check_new_user(*fields, g.db)
                    verification.check_sender(request.remote_addr or "")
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
        return render_template_string(AUTH, register=True, error=error, form=request.form, active_nav="")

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
                if not core.smtp_source():
                    raise ValueError("L'envoi d'e-mails est indisponible. Contactez l'administration de la formation.")
                verification.check_sender(request.remote_addr or "")
                session["reset"] = verification.start_reset(request.form.get("email", ""))
                return redirect(url_for("reset_password"))
            except ValueError as e:
                error = str(e)
        return render_template_string(FORGOT, step=1, error=error, form=request.form, active_nav="")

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
                session["message"] = "Mot de passe modifié. Vous pouvez vous connecter."
                return redirect(url_for("signin"))
            except ValueError as e:
                error = str(e)
        return render_template_string(FORGOT, step=2, error=error, active_nav="")

    @app.route("/compte", methods=["GET", "POST"])
    def account():
        error = None
        if request.method == "POST":
            current, new = request.form.get("current", ""), request.form.get("password", "")
            email, ip = g.me["email"], request.remote_addr or ""
            try:
                if core.login_retry_after(email, ip):
                    raise ValueError("Trop d'essais. Réessayez dans quelques minutes.")
                if not core.verify_password(g.me, current):
                    core.record_login_failure(email, ip)
                    raise ValueError("Le mot de passe actuel est incorrect.")
                if new != request.form.get("confirm", ""):
                    raise ValueError("Les deux nouveaux mots de passe sont différents.")
                if new == current:
                    raise ValueError("Choisissez un mot de passe différent de l'actuel.")
                core.check_password(new)
                core.set_password(session["uid"], new)
                core.unlock_login(email)
                session["stamp"] = core.password_stamp(core.load()["users"][session["uid"]])
                session["message"] = "Mot de passe modifié. Vos autres appareils ont été déconnectés."
                return redirect("/compte")
            except ValueError as e:
                error = str(e)
        return render_template_string(
            ACCOUNT, error=error, message=session.pop("message", None), active_nav="compte"
        )

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect("/login")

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
        error = session.pop("admin_error", None) if request.method == "GET" else None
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
            form=request.form,
            locked=db.get("locked", []),
            message=session.pop("message", None),
            outbox_count=outbox_count,
            db_backend=database.backend_label(core.DB),
            active_nav="admin",
        )

    @app.get("/admin/bilan")
    def admin_bilan():
        status_filter = request.args.get("status", "all")
        module_filter = request.args.get("module", "all")
        query = request.args.get("q", "")
        rows, counts = core.bilan_rows(g.db)
        return render_template_string(
            ADMIN_BILAN,
            rows=rows,
            counts=counts,
            modules=core.MODULES,
            status_filter=status_filter,
            module_filter=module_filter,
            query=query,
            active_nav="bilan",
        )

    @app.get("/admin/bilan-global.csv")
    def global_report():
        status_filter = request.args.get("status", "all")
        module_filter = request.args.get("module", "all")
        query = request.args.get("q", "")
        return download(
            core.global_report_csv(g.db, status_filter=status_filter, module_filter=module_filter, query=query),
            "text/csv",
            "bilan-global.csv",
        )

    @app.post("/admin/module/<mid>/<action>")
    def manage_module(mid, action):
        if mid not in core.MODULES or action not in ("open", "lock", "certify"):
            abort(404)
        if action == "certify":
            total, sent = core.certify_module(mid)
            title = core.MODULES[mid]["title"]
            if not total:
                session["message"] = f"Aucune nouvelle attestation à générer pour « {title} »."
            else:
                done = "1 attestation générée" if total == 1 else f"{total} attestations générées"
                if sent is None:
                    detail = "L'envoi par e-mail est en cours."
                elif sent == total:
                    detail = "Envoi par e-mail terminé."
                else:
                    detail = f"{total - sent} en attente d'envoi."
                session["message"] = f"{done} pour « {title} ». {detail}"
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

    @app.post("/admin/<uid>/edit")
    def edit_learner(uid):
        target = core.learners(g.db).get(uid)
        if not target:
            abort(404)
        try:
            clean_name, clean_email = core.update_user(
                uid,
                request.form.get("name", ""),
                request.form.get("email", ""),
            )
            session["message"] = f"Compte mis à jour : {clean_name} ({clean_email})."
        except ValueError as e:
            session["admin_error"] = str(e)
        return redirect("/admin#apprenants")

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

    @app.get("/u/<uid>/detail")
    def user_detail_api(uid):
        user = get_user(uid)
        data = core.learner_detail(uid, user, locked=g.db.get("locked", []))
        data["viewer_is_admin"] = bool(g.me and g.me.get("role") == "admin")
        return jsonify(data)

    @app.get("/u/<uid>/certificat.pdf")
    def certificate(uid):
        user = get_user(uid)
        if "cert" not in user:
            abort(403)
        return download(core.certificate_pdf(user), "application/pdf", "certificat.pdf")
