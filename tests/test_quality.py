import smtplib

import pytest
from apprenda import core, symbolic, verification
from app import app


def _csrf(client):
    client.get("/login")
    with client.session_transaction() as s:
        return s["csrf"]


def _login(email, password="secret123", client=None):
    client = client or app.test_client()
    return client, client.post("/login", data={"csrf": _csrf(client), "email": email, "password": password})


@pytest.fixture
def learner(isolate_runtime):
    core.add_user("u1", "Rayan", "rayan@test.com", "secret123")


@pytest.mark.parametrize("expr, op", [
    ("x*exp(x)+sin(x)", "solve"),
    ("exp(sin(x)*cos(x))*log(tan(x)+1)/sqrt(x+1)", "integrate"),
    ("(((x+1)**12)**12)**12", "expand"),
    ("((((9**12)**12)**12)**12)**12", "diff"),
    ("log(0)", "diff"),
    ("0**(-1)", "diff"),
])
def test_calculator_refuses_impossible_work_cleanly(expr, op, monkeypatch):
    monkeypatch.setattr(symbolic, "TIMEOUT", 4)
    with pytest.raises(ValueError) as e:
        symbolic.evaluate(expr, op)
    assert str(e.value)


def test_calculator_handles_edge_cases():
    assert symbolic.evaluate("abs(x)", "diff")["result"] == "sign(x)"
    assert symbolic.evaluate("x**2+1", "solve")["result"] == "-I, I"
    assert symbolic.evaluate("x-x", "solve")["result"] == "Tous les réels sont solutions"


def test_exam_code_cannot_be_replayed(learner):
    first = core.start("u1", "py", "EXAM-1")
    core.answer("u1", first["id"], {}, finish=True)
    with pytest.raises(PermissionError, match="déjà été utilisé"):
        core.start("u1", "py", " EXAM-1 ")
    second = core.start("u1", "py")
    assert "u1" not in second["seed"]


def test_unknown_answers_are_ignored(learner):
    a = core.start("u1", "py")
    q = a["qids"][0]
    assert core.answer("u1", a["id"], {q: "x" * 1000})["answers"] == {}


@pytest.mark.parametrize("name, email, password", [
    ("محمد", "a@test.com", "secret123"),
    ("N" * 81, "a@test.com", "secret123"),
    ("Sami", "a@test.com,b@test.com", "secret123"),
    ("Sami", "a\nb@test.com", "secret123"),
    ("Sami", "a@test..com", "secret123"),
    ("Sami", "a@test.com", "s" * 129),
])
def test_invalid_accounts_are_refused(isolate_runtime, name, email, password):
    with pytest.raises(ValueError):
        core.add_user("x", name, email, password)
    assert core.load()["users"] == {}


def test_password_change_signs_out_other_sessions(learner):
    mine, _ = _login("rayan@test.com")
    other, _ = _login("rayan@test.com")
    token = _csrf(mine)

    def change(current, new, confirm):
        return mine.post("/compte", data={"csrf": token, "current": current, "password": new, "confirm": confirm})

    assert "actuel est incorrect" in change("faux", "nouveau123", "nouveau123").text
    assert "sont différents" in change("secret123", "nouveau123", "autre1234").text
    assert change("secret123", "nouveau123", "nouveau123").status_code == 302
    assert mine.get("/u/u1").status_code == 200
    assert other.get("/u/u1").status_code == 302
    assert core.login("rayan@test.com", "nouveau123") == "u1"


def test_reset_unlocks_login(learner, monkeypatch):
    for _ in range(5):
        core.record_login_failure("rayan@test.com", "1.1.1.1")
    assert core.login_retry_after("rayan@test.com", "1.1.1.1") > 0
    verification.RESETS["k"] = {"uid": "u1", "email": "rayan@test.com", "code": "123456", "sent": verification.time.time(), "tries": 0}
    verification.reset("k", "123456", "nouveau123")
    assert core.login_retry_after("rayan@test.com", "1.1.1.1") == 0


def test_forgot_password_is_honest_without_mail(learner):
    client = app.test_client()
    res = client.post("/forgot", data={"csrf": _csrf(client), "email": "rayan@test.com"})
    assert "indisponible" in res.text


def test_login_returns_to_requested_page(learner):
    core.add_user("u2", "Omar", "omar@test.com", "secret123")
    for target, expected in (("/messages", "/messages"), ("/u/u1/lesson/py", "/u/u1/lesson/py"), ("/admin", "/app"), ("/u/u2", "/app")):
        client = app.test_client()
        client.get(target)
        assert _login("rayan@test.com", client=client)[1].location == expected


def test_headers_and_error_pages(learner):
    client, _ = _login("rayan@test.com")
    page = client.get("/u/u1")
    assert "script-src 'self'" in page.headers["Content-Security-Policy"]
    assert page.headers["Cache-Control"] == "no-store"
    assert "<script>" not in page.text
    missing = client.get("/logout")
    assert missing.status_code == 405 and "Action impossible" in missing.text
    assert "immutable" in client.get("/static/style.css?v=1").headers["Cache-Control"]


def test_certificates_share_one_connection_and_stay_queued_on_failure(learner, monkeypatch):
    core.add_user("u2", "Omar", "omar@test.com", "secret123")
    for uid in ("u1", "u2"):
        a = core.start(uid, "py")
        core.answer(uid, a["id"], {q: core.BANK[q]["good"] for q in a["qids"]}, finish=True)
    opened, sent = [], []

    class Server:
        def send_message(self, msg):
            if msg["To"] == "omar@test.com":
                raise smtplib.SMTPRecipientsRefused({})
            sent.append(msg["To"])

        def quit(self):
            pass

    monkeypatch.setenv("SMTP_USERNAME", "enset@test.com")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")
    monkeypatch.setattr(core, "_open_smtp", lambda cfg: opened.append(1) or Server())
    assert core.certify_module("py") == (2, 1)
    assert opened == [1] and sent == ["rayan@test.com"]
    assert [i["to"] for i in core.outbox_items()] == ["omar@test.com"]
    core.delete_user("u2")
    assert core.outbox_items() == []


def test_admin_can_edit_learner_name_and_email(isolate_runtime):
    core.add_user("adm", "Admin", "admin@test.com", "secret123", "admin")
    core.add_user("u1", "Rayan", "rayan@test.com", "secret123")
    core.add_user("u2", "Omar", "omar@test.com", "secret123")

    # Non-admin learner gets 403
    learner_client, _ = _login("rayan@test.com")
    assert learner_client.post(
        "/admin/u1/edit",
        data={"csrf": _csrf(learner_client), "name": "Hacked", "email": "hacked@test.com"},
    ).status_code == 403

    # Admin view has no inline <script> and exposes edit button + modal
    admin_client, _ = _login("admin@test.com")
    adm_page = admin_client.get("/admin")
    assert adm_page.status_code == 200
    adm_html = adm_page.get_data(as_text=True)
    assert "<script>" not in adm_html
    assert 'data-edit-user="/admin/u1/edit"' in adm_html
    token = _csrf(admin_client)

    # 1. Edit both name and email -> 302, persisted, new email logs in
    res_ok = admin_client.post(
        "/admin/u1/edit",
        data={"csrf": token, "name": "Rayan Benali", "email": "RAYAN.B@Test.com"},
    )
    assert res_ok.status_code == 302
    u1 = core.load()["users"]["u1"]
    assert u1["name"] == "Rayan Benali"
    assert u1["email"] == "rayan.b@test.com"
    assert core.login("rayan.b@test.com", "secret123") == "u1"
    assert core.login("rayan@test.com", "secret123") is None

    # 2. Edit name/casing only (keeping same email) succeeds
    res_same = admin_client.post(
        "/admin/u1/edit",
        data={"csrf": token, "name": "RAYAN BENALI", "email": "rayan.b@test.com"},
    )
    assert res_same.status_code == 302
    assert core.load()["users"]["u1"]["name"] == "RAYAN BENALI"

    # 3. Reject duplicate name, duplicate email, invalid email, Arabic/non-Latin name
    for bad_name, bad_email, expected_msg in [
        ("Omar", "rayan.b@test.com", "Ce nom est déjà utilisé."),
        ("Rayan Valid", "omar@test.com", "Cette adresse e-mail est déjà utilisée."),
        ("Rayan Valid", "not-an-email", "Adresse e-mail invalide."),
        ("محمد", "rayan.b@test.com", "lettres latines"),
    ]:
        r = admin_client.post(
            "/admin/u1/edit",
            data={"csrf": token, "name": bad_name, "email": bad_email},
            follow_redirects=True,
        )
        assert expected_msg in r.get_data(as_text=True)
        cur = core.load()["users"]["u1"]
        assert cur["name"] == "RAYAN BENALI"
        assert cur["email"] == "rayan.b@test.com"

    # 4. Admin cannot be edited via /admin/<adm>/edit or core.update_user
    assert admin_client.post(
        "/admin/adm/edit",
        data={"csrf": token, "name": "Other", "email": "other@test.com"},
    ).status_code == 404
    with pytest.raises(PermissionError):
        core.update_user("adm", "Other", "other@test.com")
