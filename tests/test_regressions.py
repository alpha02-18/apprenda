import pytest
from apprenda import certificate, core
from apprenda.web import learning
from app import app


def _csrf(client):
    client.get("/login")
    with client.session_transaction() as s:
        return s["csrf"]


def _login(client, email, password="secret123"):
    token = _csrf(client)
    return client.post("/login", data={"csrf": token, "email": email, "password": password})


def test_init_app_data_does_not_seed_demo_accounts(isolate_runtime):
    assert not hasattr(core, "seed_demo")
    core.init_app_data()
    db = core.load()
    assert core.learners(db) == {}
    admins = [u for u in db["users"].values() if u.get("role") == "admin"]
    assert len(admins) == 1


def test_add_user_validates_name_and_email(isolate_runtime):
    for bad_name in ("", "   ", "\t\n"):
        with pytest.raises(ValueError):
            core.add_user("x1", bad_name, "ok@example.com", "secret123")
    for bad_email in ("", "not-an-email", "a@localhost", "a@.com", "a@b.", "a b@example.com"):
        with pytest.raises(ValueError):
            core.add_user("x2", "Valid Name", bad_email, "secret123")
    core.add_user("ok", "  Alice  ", "  ALICE@Example.COM ", "secret123")
    u = core.load()["users"]["ok"]
    assert u["name"] == "Alice"
    assert u["email"] == "alice@example.com"


def test_ensure_accounts_idempotent_and_safe_on_collision(isolate_runtime, capsys):
    core.add_user("taken", "Existing", "admin@example.com", "secret123", "user")
    core.ensure_accounts()
    out = capsys.readouterr().out
    assert "Avertissement" in out
    assert core.load()["users"]["taken"]["role"] == "user"

    db2 = isolate_runtime / "data2.json"
    core.DB = db2
    core.ensure_accounts()
    bytes1 = db2.read_bytes()
    core.ensure_accounts()
    assert db2.read_bytes() == bytes1


def test_certificate_pdf_uses_certificate_render_and_persists_dates(isolate_runtime, monkeypatch):
    calls = []
    orig = certificate.render

    def spy(*args, **kwargs):
        calls.append((args, kwargs))
        return orig(*args, **kwargs)

    monkeypatch.setattr(certificate, "render", spy)
    core.add_user("u1", "Long Name " * 5, "u1@example.com", "secret123")
    for mid in core.MODULES:
        a = core.start("u1", mid)
        core.answer("u1", a["id"], {q: core.BANK[q]["good"] for q in a["qids"]}, finish=True)

    core.certify_module("py")
    user = core.load()["users"]["u1"]
    assert "cert_date" in user
    assert "py" in user["module_cert_dates"]
    assert len(calls) == 2

    calls.clear()
    pdf_final = core.certificate_pdf(user)
    pdf_mod = core.certificate_pdf(user, "py")
    assert pdf_final.startswith(b"%PDF")
    assert pdf_mod.startswith(b"%PDF")
    assert len(calls) == 2
    assert calls[0][1]["issued_date"] == user["cert_date"]
    assert calls[1][1]["issued_date"] == user["module_cert_dates"]["py"]


def test_report_csv_formula_escape_and_in_progress(isolate_runtime):
    core.add_user("u1", "=CMD('calc')", "u1@example.com", "secret123")
    core.start("u1", "py", "+1+1")
    csv_text = core.report_csv(core.load()["users"]["u1"]).decode("utf-8-sig")
    assert "'=CMD('calc')" in csv_text
    assert "'+1+1" in csv_text
    assert ";en cours;" in csv_text


def test_send_pending_disconnected_and_missing_to(isolate_runtime, monkeypatch):
    outbox = isolate_runtime / "outbox"
    outbox.mkdir()
    (outbox / "broken.eml").write_text("Subject: No To Header\n\nBody\n", "utf-8")
    assert core.send_pending() == (0, 0)

    (isolate_runtime / "smtp.json").write_text("{corrupt", "utf-8")
    assert core.gmail_address() is None

    monkeypatch.setattr(core, "smtp_source", lambda: "env")
    monkeypatch.setattr(core, "mail_session", lambda: (_ for _ in ()).throw(ValueError("nope")))
    sent, failed = core.send_pending()
    assert (sent, failed) == (0, 1)


def test_routes_headers_html_and_quiz_edges(isolate_runtime):
    core.add_user("a", "Admin", "admin@test.com", "secret123", "admin")
    core.add_user("u1", "Amine", "amine@test.com", "secret123")
    client = app.test_client()

    fav = client.get("/favicon.ico")
    assert fav.status_code == 404
    assert fav.headers["X-Content-Type-Options"] == "nosniff"
    assert fav.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert fav.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    home_res = client.get("/")
    assert home_res.status_code == 200
    html = home_res.get_data(as_text=True)
    assert "<!doctype html>" in html.lower()
    assert "<main" in html and 'id="apropos"' in html
    assert html.index("<main") < html.index('id="apropos"')
    assert "ENSET" in html and "Apprendo" not in html

    assert client.get("/register").status_code == 200
    _login(client, "amine@test.com")
    assert client.get("/u/u1").status_code == 200
    assert client.get("/u/u1/lesson/py").status_code == 200

    a = core.start("u1", "py", "reg-seed")
    assert client.get(f"/u/u1/quiz/{a['id']}").status_code == 200
    token = _csrf(client)
    res_save = client.post(
        f"/u/u1/quiz/{a['id']}",
        data={"csrf": token, a["qids"][0]: core.BANK[a["qids"][0]]["good"]},
    )
    assert res_save.status_code == 302

    res_fin = client.post(
        f"/u/u1/quiz/{a['id']}",
        data={"csrf": token, "action": "finish", **{q: core.BANK[q]["good"] for q in a["qids"]}},
    )
    assert res_fin.status_code == 302
    assert client.get(f"/u/u1/review/{a['id']}").status_code == 200

    core.add_user("u2", "Salma", "salma@test.com", "secret123")
    a2 = core.start("u2", "py", "lock-seed")
    _login(client, "salma@test.com")
    token2 = _csrf(client)
    core.set_lock("py", True)
    locked_post = client.post(
        f"/u/u2/quiz/{a2['id']}",
        data={"csrf": token2, "action": "finish"},
    )
    assert locked_post.status_code == 403
    core.set_lock("py", False)

    _login(client, "admin@test.com")
    assert client.get("/admin").status_code == 200
    assert client.get("/messages").status_code == 200
    token_admin = _csrf(client)
    create_res = client.post(
        "/admin",
        data={
            "csrf": token_admin,
            "name": "Second Admin",
            "email": "admin2@test.com",
            "password": "secret123",
            "role": "admin",
        },
        follow_redirects=True,
    )
    assert create_res.status_code == 200
    admin_html = create_res.get_data(as_text=True)
    assert "Second Admin" in admin_html
    assert "Compte administrateur créé" in admin_html


def test_skill_aggregation_sums_instead_of_overwriting(isolate_runtime):
    core.add_user("u1", "Test", "t@test.com", "secret123")
    db = core.load()
    db["users"]["u1"]["attempts"] = [
        {
            "id": "a1",
            "module": "py",
            "seed": "s1",
            "qids": ["py0"],
            "answers": {"py0": "float"},
            "done": True,
            "passed": False,
            "score": 50.0,
            "skills": {"Types": [1, 2], "ZeroTest": [0, 0]},
            "date": "01/01/2026 10:00",
        },
        {
            "id": "a2",
            "module": "py",
            "seed": "s2",
            "qids": ["py0"],
            "answers": {"py0": "float"},
            "done": True,
            "passed": True,
            "score": 100.0,
            "skills": {"Types": [3, 3]},
            "date": "02/01/2026 10:00",
        },
    ]
    core.save(db)
    client = app.test_client()
    _login(client, "t@test.com")
    res = client.get("/u/u1")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "80 % · Acquise" in html


def test_frontend_navigation_errors_and_forms(isolate_runtime):
    core.add_user("a", "Admin", "admin@test.com", "secret123", "admin")
    core.add_user("u1", "M. Inès", "ines@test.com", "secret123")
    client = app.test_client()

    expired = client.post("/login", data={})
    assert expired.status_code == 400
    assert "Session expirée" in expired.get_data(as_text=True)

    token = _csrf(client)
    failed = client.post("/login", data={"csrf": token, "email": "ines@test.com", "password": "mauvais-mdp"})
    assert 'value="ines@test.com"' in failed.get_data(as_text=True)

    _login(client, "ines@test.com")
    missing = client.get("/introuvable")
    assert missing.status_code == 404
    assert "Déconnexion" in missing.get_data(as_text=True)
    dashboard = client.get("/u/u1").get_data(as_text=True)
    assert 'href="/u/u1#modules"' in dashboard
    assert 'href="/u/u1/lesson/py">Commencer le cours' in dashboard

    _login(client, "admin@test.com")
    admin_html = client.get("/admin").get_data(as_text=True)
    assert "#programme" not in admin_html
    assert 'action="/admin/bilan"' in admin_html


def test_timeline_activity_and_search_are_accurate(isolate_runtime):
    core.add_user("u1", "M. Inès", "ines@test.com", "secret123")
    core.add_user("u2", "Omar", "omar@test.com", "secret123")
    db = core.load()
    for uid, date, score in (("u1", "01/01/2020 10:00", 62.5), ("u2", "02/01/2020 10:00", 80.0)):
        db["users"][uid]["attempts"] = [{
            "id": f"{uid}-a", "module": "py", "seed": "s", "qids": [], "answers": {},
            "done": True, "passed": score >= 70, "score": score, "skills": {}, "date": date,
        }]
    stats = core.analytics(db)
    assert all(p["value"] is None for p in stats["timeline"]["6m"]["points"])
    assert "Omar" in stats["recent_activity"][0]["title"]
    assert "M. Inès" in stats["recent_activity"][1]["title"]
    assert "62,5 %" in stats["recent_activity"][1]["title"]
    rows, _counts = core.bilan_rows(db, query="ines")
    assert [r["uid"] for r in rows] == ["u1"]


def test_duplicate_name_rejected_across_flows(isolate_runtime, monkeypatch):
    import re
    from apprenda import verification

    # 1. Direct core.add_user checks (exact, case, whitespace, collapsed spaces, accents)
    core.add_user("u-alice", "Alice", "alice@test.com", "secret123")
    core.add_user("u-jean", "Jean   Dupont", "jean@test.com", "secret123")
    core.add_user("u-ines", "Inès", "ines@test.com", "secret123")
    assert core.load()["users"]["u-jean"]["name"] == "Jean Dupont"

    for idx, (dup_name, email) in enumerate([
        ("Alice", "alice2@test.com"),
        ("ALICE", "alice3@test.com"),
        ("  alice  ", "alice4@test.com"),
        ("Jean Dupont", "jean2@test.com"),
        ("jean   dupont", "jean3@test.com"),
        ("Ines", "ines2@test.com"),
    ]):
        with pytest.raises(ValueError, match="Ce nom est déjà utilisé."):
            core.add_user(f"dup-{idx}", dup_name, email, "secret123")

    client = app.test_client()

    # 2. /register without SMTP rejects duplicate name and creates no account
    token = _csrf(client)
    res_reg = client.post(
        "/register",
        data={"csrf": token, "name": "alice", "email": "new-alice@test.com", "password": "secret123"},
    )
    assert res_reg.status_code == 200
    assert "Ce nom est déjà utilisé." in res_reg.get_data(as_text=True)
    assert all(u["email"] != "new-alice@test.com" for u in core.load()["users"].values())

    # 3. /register with SMTP rejects duplicate name before sending code, and at confirm on race
    sent = []
    verification.PENDING.clear()
    monkeypatch.setattr(core, "smtp_source", lambda: "env")
    monkeypatch.setattr(core, "deliver", sent.append)
    res_smtp_dup = client.post(
        "/register",
        data={"csrf": token, "name": "Ines", "email": "new-ines@test.com", "password": "secret123"},
    )
    assert res_smtp_dup.status_code == 200
    assert "Ce nom est déjà utilisé." in res_smtp_dup.get_data(as_text=True)
    assert sent == []

    # Start valid pending registration, then take the name before confirm
    res_ok = client.post(
        "/register",
        data={"csrf": token, "name": "Nadia", "email": "nadia@test.com", "password": "secret123"},
    )
    assert res_ok.status_code == 302
    assert len(sent) == 1
    code = re.search(r"\d{6}", sent[0].get_body(("plain",)).get_content()).group()
    core.add_user("u-nadia-first", "nadia", "nadia-first@test.com", "secret123")
    res_confirm = client.post("/register/confirmer", data={"csrf": token, "code": code})
    assert res_confirm.status_code == 200
    assert "Ce nom est déjà utilisé." in res_confirm.get_data(as_text=True)
    assert all(u["email"] != "nadia@test.com" for u in core.load()["users"].values())

    # 4. /admin account creation rejects duplicate name for both learner and admin roles
    core.add_user("adm", "Admin", "admin@test.com", "secret123", "admin")
    _login(client, "admin@test.com")
    token_adm = _csrf(client)
    for role, email in (("user", "dup-learner@test.com"), ("admin", "dup-admin@test.com")):
        res_adm = client.post(
            "/admin",
            data={"csrf": token_adm, "name": "  ALICE  ", "email": email, "password": "secret123", "role": role},
        )
        assert res_adm.status_code == 200
        assert "Ce nom est déjà utilisé." in res_adm.get_data(as_text=True)
        assert all(u["email"] != email for u in core.load()["users"].values())


def test_review_next_module_navigation(isolate_runtime):
    core.add_user("u1", "Rayan", "rayan@test.com", "secret123")
    client = app.test_client()
    _login(client, "rayan@test.com")

    # Failed attempt on py keeps Relire le cours (next module data is still locked)
    a_fail = core.start("u1", "py", "fail-py")
    core.answer("u1", a_fail["id"], {}, finish=True)
    fail_html = client.get(f"/u/u1/review/{a_fail['id']}").get_data(as_text=True)
    assert "Relire le cours" in fail_html
    assert "Module suivant" not in fail_html
    assert 'href="/u/u1/lesson/data"' not in fail_html

    # Passing py shows Module suivant -> /u/u1/lesson/data
    a_py = core.start("u1", "py", "pass-py")
    core.answer("u1", a_py["id"], {q: core.BANK[q]["good"] for q in a_py["qids"]}, finish=True)
    py_html = client.get(f"/u/u1/review/{a_py['id']}").get_data(as_text=True)
    assert "Module suivant" in py_html
    assert 'href="/u/u1/lesson/data"' in py_html

    # Passing data and final module cf shows Voir mon certificat -> /u/u1#certificat
    a_data = core.start("u1", "data", "pass-data")
    core.answer("u1", a_data["id"], {q: core.BANK[q]["good"] for q in a_data["qids"]}, finish=True)
    a_cf = core.start("u1", "cf", "pass-cf")
    core.answer("u1", a_cf["id"], {q: core.BANK[q]["good"] for q in a_cf["qids"]}, finish=True)
    cf_html = client.get(f"/u/u1/review/{a_cf['id']}").get_data(as_text=True)
    assert "Voir mon certificat" in cf_html
    assert 'href="/u/u1#certificat"' in cf_html


def test_review_never_displays_correction(isolate_runtime):
    assert not hasattr(learning, "WHY")
    assert not hasattr(learning, "why_text")

    core.add_user("adm", "Admin", "admin@test.com", "secret123", "admin")
    core.add_user("u1", "Rayan", "rayan@test.com", "secret123")

    failed_attempts = []
    for idx in range(core.MAX_TRIES):
        att = core.start("u1", "py", f"fail-all-{idx}")
        right_q = min(att["qids"], key=lambda q: core.BANK[q]["weight"])
        replies = {
            q: (core.BANK[q]["good"] if q == right_q else core.BANK[q]["options"][1])
            for q in att["qids"]
        }
        core.answer("u1", att["id"], replies, finish=True)
        failed_attempts.append(att)

    assert core.status(core.load()["users"]["u1"], "py") == "épuisé"

    def _assert_no_correction(html, att):
        assert "Note pondérée" in html
        assert "Retour par compétence" in html
        for forbidden in (
            "Bonne réponse", "Explication", "Correction", "Corrigé",
            "✓ Juste", "✗ À revoir", "review-card",
            *[core.BANK[q]["text"] for q in att["qids"]],
        ):
            assert forbidden not in html

    client = app.test_client()
    _login(client, "rayan@test.com")
    dash_html = client.get("/u/u1").get_data(as_text=True)
    assert "<th>Résultat</th>" in dash_html
    assert "Correction" not in dash_html
    assert "corrections expliquées" not in dash_html

    # Failed attempts (even after all 3 tries) never display corrections
    for att in (failed_attempts[0], failed_attempts[-1]):
        res = client.get(f"/u/u1/review/{att['id']}")
        assert res.status_code == 200
        _assert_no_correction(res.get_data(as_text=True), att)

    # Admin view of failed attempt also never displays corrections
    _login(client, "admin@test.com")
    adm_res = client.get(f"/u/u1/review/{failed_attempts[-1]['id']}")
    assert adm_res.status_code == 200
    _assert_no_correction(adm_res.get_data(as_text=True), failed_attempts[-1])

    # Passed attempt also never displays corrections
    core.reset_attempts("u1")
    passed_att = core.start("u1", "py", "pass-after-reset")
    core.answer("u1", passed_att["id"], {q: core.BANK[q]["good"] for q in passed_att["qids"]}, finish=True)
    _login(client, "rayan@test.com")
    pass_res = client.get(f"/u/u1/review/{passed_att['id']}")
    assert pass_res.status_code == 200
    _assert_no_correction(pass_res.get_data(as_text=True), passed_att)


def test_certificate_pdf_matches_preview_elements():
    import base64
    import re
    import zlib

    def _pdf_text(pdf_bytes):
        chunks = []
        for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf_bytes, re.DOTALL):
            raw = match.group(1).strip()
            dec = None
            try:
                dec = zlib.decompress(raw)
            except Exception:
                try:
                    a85 = raw if raw.startswith(b"<~") else b"<~" + raw
                    dec = zlib.decompress(base64.a85decode(a85, adobe=True))
                except Exception:
                    pass
            if dec and b"BT" in dec and b"ET" in dec:
                chunks.append(dec.decode("cp1252", errors="ignore"))
        text = "\n".join(chunks)
        text = text.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
        return re.sub(
            r"\\([0-7]{3})",
            lambda m: bytes([int(m.group(1), 8)]).decode("cp1252") if int(m.group(1), 8) < 256 else m.group(0),
            text,
        )

    final_pdf = certificate.render(
        "BOUELKHEIR Ayoub",
        ["Bases de Python", "Analyse de données", "Calcul formel"],
        "CERT-TEST123",
        issued_date="31/12/2026",
    )
    assert final_pdf.startswith(b"%PDF")
    final_txt = _pdf_text(final_pdf)
    for expected in (
        "CERTIFICAT DE RÉUSSITE",
        "FORMATION PYTHON",
        "Décerné à",
        "BOUELKHEIR AYOUB",
        "31 décembre 2026",
        "La Direction",
        "ENSET Mohammedia",
        "Le Responsable",
        "Formation Python",
        "VALIDÉ",
        "CERT-TEST123",
    ):
        assert expected in final_txt, f"Missing '{expected}' in final certificate PDF"

    mod_pdf = certificate.render(
        "BOUELKHEIR Ayoub",
        ["Bases de Python"],
        "CERT-MOD456",
        issued_date="31/12/2026",
    )
    mod_txt = _pdf_text(mod_pdf)
    for expected in ("BASES DE PYTHON", "Bases de Python", "La Direction", "Le Responsable", "CERT-MOD456"):
        assert expected in mod_txt, f"Missing '{expected}' in module certificate PDF"
