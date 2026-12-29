"""Pages de la messagerie, communes aux apprenants et aux administrateurs."""
import io

from flask import abort, g, redirect, render_template_string, request, send_file, session

from apprenda import core, message_store as store, messaging
from apprenda.web.design import CSRF, FOOT, HEAD

PER_PAGE = 30

CLIP = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true"><path d="M21.4 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.2-9.19a4 4 0 0 1 '
    '5.65 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"></path></svg>'
)

ALERTS = """
  {% if error %}<div class="alert alert-err" role="alert"><span>{{error}}</span></div>{% endif %}
  {% if message %}<div class="alert alert-ok" role="status"><span>{{message}}</span></div>{% endif %}
"""

UPLOAD = """
      <div class="field">
        <div class="upload" data-upload data-max-files="{{limits.files}}" data-max-size="{{limits.size}}" data-max-total="{{limits.total}}">
          <label class="btn btn-alt btn-sm upload-btn">""" + CLIP + """Joindre des fichiers
            <input type="file" name="files" multiple accept="{{limits.accept}}">
          </label>
          <span class="upload-hint">Images, PDF, Word, Excel, PowerPoint, texte ou Python. {{limits.files}} fichiers max, {{limits.size // 1048576}} Mo chacun, {{limits.total // 1048576}} Mo au total.</span>
          <p class="upload-error" role="alert" hidden></p>
          <ul class="upload-list"></ul>
        </div>
      </div>
"""

EMAIL_OPTION = """
      <label class="check-line{{' is-off' if not mail_ready}}">
        <input type="checkbox" name="email" value="1" {{'checked' if mail_ready and email_checked}} {{'disabled' if not mail_ready}}>
        <span>Envoyer aussi une copie par e-mail{% if not mail_ready %}<small>L'envoi par e-mail n'est pas disponible pour le moment. Le message sera visible dans la Messagerie.</small>{% endif %}</span>
      </label>
"""

INBOX = "{% set page_title = 'Messagerie' %}" + HEAD + """<main id="contenu" class="page-main page-mail">
  <div class="mail-head">
    <div>
      <h1>Messagerie</h1>
      <p>{{'Échangez avec les apprenants et envoyez vos annonces.' if is_admin else "Échangez avec l'administration de la formation."}}</p>
    </div>
    <a class="btn" href="/messages/nouveau">Nouveau message</a>
  </div>""" + ALERTS + """
  {% if is_admin %}
  <nav class="mail-tabs" aria-label="Dossiers">
    <a class="bilan-pill {{'active' if tab == 'recus'}}" href="/messages" {{'aria-current=page' if tab == 'recus'}}>Réception{% if unread_messages %} <span class="bilan-pill-count">{{unread_messages}}</span>{% endif %}</a>
    <a class="bilan-pill {{'active' if tab == 'envoyes'}}" href="/messages?vue=envoyes" {{'aria-current=page' if tab == 'envoyes'}}>Envoyés</a>
    <a class="bilan-pill {{'active' if tab == 'attente'}}" href="/messages?vue=attente" {{'aria-current=page' if tab == 'attente'}}>Certificats en attente{% if outbox %} <span class="bilan-pill-count">{{outbox|length}}</span>{% endif %}</a>
  </nav>
  {% endif %}

  {% if tab == 'recus' %}
  <section class="panel-card mail-panel">
    <form class="mail-search" method="get" action="/messages" role="search">
      <input class="input" type="search" name="q" value="{{query}}" placeholder="Rechercher un message..." aria-label="Rechercher un message">
      <button type="submit" class="btn btn-alt">Rechercher</button>
    </form>
    <ul class="mail-list">
      {% for t in threads %}
      <li>
        <a class="mail-row {{'is-unread' if t.unread}}" href="/messages/t/{{t.id}}">
          <span class="mail-avatar" aria-hidden="true">{{t.initials}}</span>
          <span class="mail-main">
            <span class="mail-line"><strong>{{t.who}}</strong>{% if t.message_count > 1 %}<span class="mail-count">{{t.message_count}}</span>{% endif %}{% if t.unread %}<span class="badge badge-bases">Nouveau</span>{% endif %}</span>
            <span class="mail-subject">{{t.subject}}</span>
            <span class="mail-snippet">{{'Vous : ' if t.last_from_admin == is_admin}}{{t.last_body}}</span>
          </span>
          <span class="mail-side"><time>{{t.when}}</time>{% if t.has_files %}<span class="mail-clip" title="Contient une pièce jointe">""" + CLIP + """</span>{% endif %}</span>
        </a>
      </li>
      {% else %}
      <li class="mail-empty">{% if query %}Aucun message ne correspond à votre recherche.{% elif is_admin %}Aucun message reçu pour le moment.{% else %}Aucun message pour le moment. Écrivez à l'administration si vous avez une question.{% endif %}</li>
      {% endfor %}
    </ul>
    {% if pages > 1 %}
    <div class="mail-pages">
      {% if page > 1 %}<a class="btn btn-alt btn-sm" href="/messages?page={{page - 1}}&q={{query|urlencode}}">← Plus récents</a>{% endif %}
      <span>Page {{page}} sur {{pages}}</span>
      {% if page < pages %}<a class="btn btn-alt btn-sm" href="/messages?page={{page + 1}}&q={{query|urlencode}}">Plus anciens →</a>{% endif %}
    </div>
    {% endif %}
  </section>

  {% elif tab == 'envoyes' %}
  <section class="panel-card">
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>Objet</th><th>Destinataires</th><th>E-mail</th><th>Date</th></tr></thead>
        <tbody>
          {% for b in batches %}
          <tr>
            <td><a class="table-link" href="/messages/envoi/{{b.id}}">{{b.subject}}</a><div class="cell-sub">par {{b.sender_name}}</div></td>
            <td>{{b.target}}{% if b.total > 1 %}<div class="cell-sub">{{b.total}} personnes</div>{% endif %}</td>
            <td>{% if not b.emails %}<span class="badge badge-neutral">Non demandé</span>{% elif b.failed %}<span class="badge badge-err">{{b.sent}} / {{b.emails}} envoyés</span>{% elif b.sent < b.emails %}<span class="badge badge-warn">{{b.sent}} / {{b.emails}} envoyés</span>{% else %}<span class="badge badge-ok">{{b.sent}} / {{b.emails}} envoyés</span>{% endif %}</td>
            <td class="cell-date">{{b.when}}</td>
          </tr>
          {% else %}
          <tr><td colspan="4" class="cell-sub">Aucun message envoyé pour le moment.</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </section>

  {% else %}
  <section class="panel-card">
    <div class="mail-panel-head">
      <p>Certificats générés dont l'e-mail n'est pas encore parti.</p>
      {% if mail_ready and outbox %}<form method="post" action="/messages/attente/envoyer">""" + CSRF + """<button type="submit" class="btn btn-sm">Envoyer maintenant</button></form>{% endif %}
    </div>
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>Destinataire</th><th>Objet</th><th>Statut</th></tr></thead>
        <tbody>
          {% for item in outbox %}
          <tr><td>{{item.to}}</td><td>{{item.subject}}</td><td><span class="badge badge-warn">En attente</span></td></tr>
          {% else %}
          <tr><td colspan="3" class="cell-sub">Aucun e-mail en attente d'envoi.</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </section>
  {% endif %}
</main>""" + FOOT

COMPOSE = "{% set page_title = 'Nouveau message' %}" + HEAD + """<main id="contenu" class="page-main page-narrow">
  <a class="back-link" href="/messages">← Retour à la messagerie</a>
  <h1 class="mail-title">Nouveau message</h1>""" + ALERTS + """
  <form class="panel-card" method="post" enctype="multipart/form-data" id="compose-form">""" + CSRF + """
    {% if is_admin %}
    <fieldset class="field recipients">
      <legend>Destinataires</legend>
      <div class="mode-pills">
        <label class="mode-pill"><input type="radio" name="mode" value="people" {{'checked' if mode == 'people'}}><span>Personnes</span></label>
        <label class="mode-pill"><input type="radio" name="mode" value="group" {{'checked' if mode == 'group'}}><span>Groupe</span></label>
        <label class="mode-pill"><input type="radio" name="mode" value="all" {{'checked' if mode == 'all'}}><span>Tout le monde ({{people|length}})</span></label>
      </div>
      <div data-mode="people">
        <input class="input" type="search" id="people-search" placeholder="Rechercher un nom ou un e-mail..." aria-label="Rechercher un apprenant" autocomplete="off">
        <div class="people-list">
          {% for uid, u in people %}
          <label class="people-item" data-person="{{u.name}} {{u.email}}">
            <input type="checkbox" name="to" value="{{uid}}" {{'checked' if uid in chosen}}>
            <span><strong>{{u.name}}</strong><small>{{u.email}}</small></span>
          </label>
          {% else %}
          <p class="mail-empty">Aucun apprenant enregistré.</p>
          {% endfor %}
        </div>
        <p class="field-hint" id="people-count" aria-live="polite"></p>
      </div>
      <div data-mode="group">
        <select class="input" name="group" aria-label="Groupe">
          <option value="">Choisir un groupe</option>
          {% for gr in groups %}<option value="{{gr.key}}" data-count="{{gr.uids|length}}" {{'selected' if gr.key == group}} {{'disabled' if not gr.uids}}>{{gr.label}} ({{gr.uids|length}})</option>{% endfor %}
        </select>
      </div>
      <p class="field-hint recipients-note" data-mode="all" data-count="{{people|length}}">Chaque apprenant reçoit son propre message et ne voit pas les autres destinataires.</p>
    </fieldset>
    {% else %}
    <p class="mail-to"><span>À</span> Administration de la formation</p>
    {% endif %}
    <div class="field">
      <label for="msg-subject">Objet</label>
      <input class="input" id="msg-subject" name="subject" maxlength="{{limits.subject}}" value="{{subject}}" required>
    </div>
    <div class="field">
      <label for="msg-body">Message</label>
      <textarea class="input textarea" id="msg-body" name="body" rows="9" maxlength="{{limits.body}}" required>{{body}}</textarea>
    </div>""" + UPLOAD + """
    {% if is_admin %}""" + EMAIL_OPTION + """{% endif %}
    <div class="mail-actions"><button type="submit" class="btn">Envoyer</button><a class="btn btn-alt" href="/messages">Annuler</a></div>
  </form>
</main>""" + FOOT

THREAD = "{% set page_title = thread.subject %}" + HEAD + """<main id="contenu" class="page-main page-narrow">
  <a class="back-link" href="/messages">← Retour à la messagerie</a>
  <div class="mail-head">
    <div>
      <h1 class="mail-title">{{thread.subject}}</h1>
      <p>{% if is_admin %}Conversation avec <a class="table-link" href="/u/{{thread.uid}}">{{person.name}}</a> · {{person.email}}{% else %}Conversation avec l'administration{% endif %}</p>
    </div>
    {% if is_admin %}<form method="post" action="/messages/t/{{thread.id}}/supprimer" data-confirm="Supprimer cette conversation pour vous et pour {{person.name}} ? Les pièces jointes seront aussi supprimées." data-confirm-danger>""" + CSRF + """<button type="submit" class="btn btn-danger-outline btn-sm">Supprimer</button></form>{% endif %}
  </div>""" + ALERTS + """
  <ol class="chat">
    {% for m in messages %}
    <li class="chat-item {{'is-mine' if m.from_admin == is_admin}}">
      <article class="chat-bubble">
        <header><strong>{{m.sender_name}}</strong>{% if m.from_admin %}<span class="badge badge-neutral">Administration</span>{% endif %}<time>{{m.when}}</time></header>
        <div class="chat-body">{{m.body}}</div>
        {% if m.files %}
        <ul class="chat-files">
          {% for f in m.files %}
          <li><a class="chat-file" href="/messages/t/{{thread.id}}/fichier/{{f.id}}" target="_blank" rel="noopener">
            {% if f.mime.startswith('image/') %}<img src="/messages/t/{{thread.id}}/fichier/{{f.id}}" alt="" loading="lazy">{% else %}<span class="file-ext" aria-hidden="true">{{f.name.rsplit('.', 1)[-1]}}</span>{% endif %}
            <span><strong>{{f.name}}</strong><small>{{f.size_label}}</small></span>
          </a></li>
          {% endfor %}
        </ul>
        {% endif %}
        {% if is_admin and m.email %}
        <footer>
          {% if m.email == 'sent' %}<span class="badge badge-ok">E-mail envoyé</span>{% elif m.email == 'pending' %}<span class="badge badge-warn">E-mail en cours d'envoi</span>{% else %}<span class="badge badge-err">E-mail non envoyé</span>
          <form method="post" action="/messages/t/{{thread.id}}/renvoyer/{{m.id}}">""" + CSRF + """<button type="submit" class="btn btn-alt btn-sm">Renvoyer</button></form>{% endif %}
        </footer>
        {% endif %}
      </article>
    </li>
    {% endfor %}
  </ol>
  <form class="panel-card" method="post" enctype="multipart/form-data" id="reponse">""" + CSRF + """
    <div class="field">
      <label for="msg-body">Votre réponse</label>
      <textarea class="input textarea" id="msg-body" name="body" rows="4" maxlength="{{limits.body}}" required>{{body}}</textarea>
    </div>""" + UPLOAD + """
    {% if is_admin %}""" + EMAIL_OPTION + """{% endif %}
    <div class="mail-actions"><button type="submit" class="btn">Envoyer la réponse</button></div>
  </form>
</main>""" + FOOT

BATCH = "{% set page_title = batch.subject %}" + HEAD + """<main id="contenu" class="page-main page-narrow">
  <a class="back-link" href="/messages?vue=envoyes">← Retour aux messages envoyés</a>
  <div class="mail-head">
    <div>
      <h1 class="mail-title">{{batch.subject}}</h1>
      <p>{{batch.target}} · {{rows|length}} destinataire{{'s' if rows|length > 1}} · {{batch.when}} · par {{batch.sender_name}}</p>
    </div>
    {% if failed %}<form method="post" action="/messages/envoi/{{batch.id}}/relancer">""" + CSRF + """<button type="submit" class="btn btn-sm">Relancer {{failed}} e-mail{{'s' if failed > 1}}</button></form>{% endif %}
  </div>""" + ALERTS + """
  <section class="panel-card mail-original">
    <div class="chat-body">{{rows[0].body}}</div>
    {% if rows[0].files %}<ul class="chat-files">{% for f in rows[0].files %}<li><a class="chat-file" href="/messages/t/{{rows[0].thread_id}}/fichier/{{f.id}}" target="_blank" rel="noopener"><span class="file-ext" aria-hidden="true">{{f.name.rsplit('.', 1)[-1]}}</span><span><strong>{{f.name}}</strong><small>{{f.size_label}}</small></span></a></li>{% endfor %}</ul>{% endif %}
  </section>
  <section class="panel-card">
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr><th>Apprenant</th><th>E-mail</th><th>Conversation</th></tr></thead>
        <tbody>
          {% for r in rows %}
          <tr>
            <td><strong>{{r.person.name}}</strong><div class="cell-sub">{{r.person.email}}</div></td>
            <td>{% if r.email == 'sent' %}<span class="badge badge-ok">Envoyé</span>{% elif r.email == 'pending' %}<span class="badge badge-warn">En cours</span>{% elif r.email == 'failed' %}<span class="badge badge-err">Non envoyé</span>{% else %}<span class="badge badge-neutral">Non demandé</span>{% endif %}</td>
            <td><a class="table-link" href="/messages/t/{{r.thread_id}}">Ouvrir</a></td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </section>
</main>""" + FOOT


def unread_count():
    me = getattr(g, "me", None)
    if not me:
        return 0
    try:
        return store.count_unread(core.DB, None if me["role"] == "admin" else session.get("uid"))
    except Exception:
        return 0


def register(app):
    app.config["MAX_CONTENT_LENGTH"] = messaging.MAX_REQUEST_SIZE

    def is_admin():
        return g.me["role"] == "admin"

    def admin_only():
        if not is_admin():
            abort(403)

    def render(template, status=200, **ctx):
        ctx.setdefault("error", None)
        ctx.setdefault("message", session.pop("message", None))
        return render_template_string(
            template,
            is_admin=is_admin(),
            mail_ready=bool(core.smtp_source()),
            limits={
                "files": messaging.MAX_FILES, "size": messaging.MAX_FILE_SIZE, "total": messaging.MAX_TOTAL_SIZE,
                "subject": messaging.SUBJECT_MAX, "body": messaging.BODY_MAX, "accept": messaging.ACCEPT,
            },
            active_nav="messagerie",
            **ctx,
        ), status

    def open_thread(tid):
        thread, messages = store.get_thread(tid, core.DB)
        if not thread or thread["uid"] not in g.db["users"]:
            abort(404)
        if not is_admin() and thread["uid"] != session["uid"]:
            abort(404)
        return thread, messages

    def with_sizes(files):
        return [{**f, "size_label": messaging.format_size(f["size"])} for f in files]

    @app.get("/admin/gmail")
    def old_mail_page():
        return redirect("/messages")

    @app.get("/messages")
    def inbox():
        tab = request.args.get("vue", "recus") if is_admin() else "recus"
        if tab not in ("recus", "envoyes", "attente"):
            tab = "recus"
        outbox = core.outbox_items() if is_admin() else []
        query = request.args.get("q", "").strip()[:100]
        threads, batches, page, pages = [], [], 1, 1
        if tab == "recus":
            found = store.list_threads(core.DB, None if is_admin() else session["uid"])
            found = messaging.search(found, g.db, query, is_admin())
            pages = max(1, -(-len(found) // PER_PAGE))
            page = min(pages, max(1, request.args.get("page", 1, type=int)))
            for t in found[(page - 1) * PER_PAGE:page * PER_PAGE]:
                who = g.db["users"].get(t["uid"], {}).get("name", "Compte supprimé") if is_admin() else "Administration"
                threads.append({
                    **t, "who": who, "initials": messaging.initials(who),
                    "unread": t["unread_admin"] if is_admin() else t["unread_user"],
                    "when": messaging.format_when(t["updated_at"]),
                })
        elif tab == "envoyes":
            batches = [{**b, "when": messaging.format_full(b["created_at"])} for b in store.list_batches(core.DB)]
        return render(
            INBOX, tab=tab, threads=threads, batches=batches, outbox=outbox, query=query, page=page, pages=pages
        )

    @app.route("/messages/nouveau", methods=["GET", "POST"])
    def compose():
        form, error = request.form, None
        mode = form.get("mode", "people")
        chosen = form.getlist("to") or request.args.getlist("to")
        if request.method == "POST":
            subject, body, uploads = form.get("subject"), form.get("body"), request.files.getlist("files")
            try:
                if is_admin():
                    uids, label = messaging.resolve_recipients(g.db, mode, chosen, form.get("group", ""))
                    bid = messaging.send_to(
                        g.db, session["uid"], uids, label, subject, body, uploads, email=form.get("email") == "1"
                    )
                    session["message"] = "Message envoyé." if len(uids) == 1 else f"Message envoyé à {len(uids)} apprenants."
                    return redirect(f"/messages/envoi/{bid}")
                tid = messaging.write_to_admins(g.db, session["uid"], subject, body, uploads)
                session["message"] = "Message envoyé à l'administration."
                return redirect(f"/messages/t/{tid}")
            except ValueError as e:
                error = str(e)
        people = sorted(core.learners(g.db).items(), key=lambda p: (p[0] not in chosen, core._fold(p[1]["name"]))) if is_admin() else []
        return render(
            COMPOSE, error=error, mode=mode, chosen=chosen, people=people,
            groups=messaging.groups(g.db) if is_admin() else [], group=form.get("group", ""),
            subject=form.get("subject", ""), body=form.get("body", ""),
            email_checked=form.get("email") == "1" if request.method == "POST" else True,
        )

    @app.route("/messages/t/<tid>", methods=["GET", "POST"])
    def conversation(tid):
        thread, messages = open_thread(tid)
        error = None
        if request.method == "POST":
            try:
                messaging.reply(
                    g.db, session["uid"], thread, request.form.get("body"),
                    request.files.getlist("files"), email=request.form.get("email") == "1",
                )
                session["message"] = "Réponse envoyée."
                return redirect(f"/messages/t/{tid}")
            except ValueError as e:
                error = str(e)
        elif thread["unread_admin" if is_admin() else "unread_user"]:
            store.mark_read(tid, is_admin(), core.DB)
        shown = [
            {**m, "when": messaging.format_full(m["created_at"]), "email": messaging.email_state(m),
             "files": with_sizes(m["files"])}
            for m in messages
        ]
        return render(
            THREAD, error=error, thread=thread, person=g.db["users"][thread["uid"]], messages=shown,
            body=request.form.get("body", ""),
            email_checked=request.form.get("email") == "1" if request.method == "POST" else True,
        )

    @app.post("/messages/t/<tid>/supprimer")
    def delete_conversation(tid):
        admin_only()
        open_thread(tid)
        store.delete_threads(core.DB, tid=tid)
        session["message"] = "Conversation supprimée."
        return redirect("/messages")

    @app.post("/messages/t/<tid>/renvoyer/<mid>")
    def resend_message(tid, mid):
        admin_only()
        thread, messages = open_thread(tid)
        targets = [{**m, "uid": thread["uid"]} for m in messages if m["id"] == mid]
        try:
            count = messaging.retry(g.db, targets, thread["subject"])
            session["message"] = "Nouvel envoi lancé." if count else "Cet e-mail est déjà parti ou en cours d'envoi."
        except ValueError as e:
            session["message"] = str(e)
        return redirect(f"/messages/t/{tid}")

    @app.get("/messages/t/<tid>/fichier/<fid>")
    def message_file(tid, fid):
        _thread, messages = open_thread(tid)
        if not any(f["id"] == fid for m in messages for f in m["files"]):
            abort(404)
        stored = store.get_file(fid, core.DB)
        if not stored:
            abort(404)
        response = send_file(
            io.BytesIO(stored["data"]), mimetype=stored["mime"], download_name=stored["name"],
            as_attachment=not stored["mime"].startswith("image/"),
        )
        response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response.headers["Cache-Control"] = "private, max-age=3600"
        return response

    @app.get("/messages/envoi/<bid>")
    def sent_batch(bid):
        admin_only()
        batch, messages = store.get_batch(bid, core.DB)
        if not batch or not messages:
            abort(404)
        rows = [
            {**m, "email": messaging.email_state(m), "files": with_sizes(m["files"]),
             "person": g.db["users"].get(m["uid"], {"name": "Compte supprimé", "email": ""})}
            for m in messages
        ]
        rows.sort(key=lambda r: core._fold(r["person"]["name"]))
        return render(
            BATCH, batch={**batch, "when": messaging.format_full(batch["created_at"])}, rows=rows,
            failed=sum(1 for r in rows if r["email"] == "failed"),
        )

    @app.post("/messages/envoi/<bid>/relancer")
    def retry_batch(bid):
        admin_only()
        batch, messages = store.get_batch(bid, core.DB)
        if not batch:
            abort(404)
        try:
            count = messaging.retry(g.db, messages, batch["subject"])
            session["message"] = f"Nouvel envoi lancé pour {count} e-mail{'s' if count > 1 else ''}." if count else "Aucun e-mail à relancer."
        except ValueError as e:
            session["message"] = str(e)
        return redirect(f"/messages/envoi/{bid}")

    @app.post("/messages/attente/envoyer")
    def send_waiting():
        admin_only()
        sent, failed = core.send_pending()
        session["message"] = f"{sent} e-mail{'s' if sent > 1 else ''} envoyé{'s' if sent > 1 else ''}, {failed} échec{'s' if failed > 1 else ''}."
        return redirect("/messages?vue=attente")
