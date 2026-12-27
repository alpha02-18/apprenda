import pytest
from apprenda import core
from app import app


@pytest.fixture(autouse=True)
def sandbox(isolate_runtime, monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    core.add_user("t", "Test", "t@example.com", "secret123")


def _csrf(client):
    client.get("/login")
    with client.session_transaction() as s:
        return s["csrf"]


def _login(client, email, password="secret123"):
    token = _csrf(client)
    return client.post("/login", data={"csrf": token, "email": email, "password": password})


def test_module_verrouille():
    with pytest.raises(PermissionError):
        core.start("t", "data")


def test_derniere_tentative_echouee():
    for _ in range(core.MAX_TRIES):
        a = core.start("t", "py")
        core.answer("t", a["id"], {}, finish=True)
    with pytest.raises(PermissionError):
        core.start("t", "py")
    with pytest.raises(PermissionError):
        core.certify("t")
    assert "cert" not in core.load()["users"]["t"]


def test_reprise_et_graine():
    a = core.start("t", "py", "abc")
    q = a["qids"][0]
    core.answer("t", a["id"], {q: core.BANK[q]["good"]})
    b = core.start("t", "py")
    assert b["id"] == a["id"] and b["answers"][q] == core.BANK[q]["good"]
    assert len(set(b["qids"])) == core.N
    core.add_user("t2", "Autre", "a@example.com")
    assert core.start("t2", "py", "abc")["qids"] == a["qids"]


def test_certificat_complet():
    for m in core.MODULES:
        a = core.start("t", m)
        core.answer("t", a["id"], {q: core.BANK[q]["good"] for q in a["qids"]}, finish=True)
    user = core.load()["users"]["t"]
    assert core.certify("t") == user["cert"]
    assert core.certificate_pdf(user).startswith(b"%PDF")


def test_validation_scenario_http_routes():
    client = app.test_client()
    _login(client, "t@example.com")
    token = _csrf(client)

    # 1. Locked prerequisite module stays inaccessible (lesson + quiz start -> 403)
    assert client.get("/u/t/lesson/data").status_code == 403
    assert client.post("/u/t/start/data", data={"csrf": token}).status_code == 403

    # 2. Save & resume preserves checked answers on subsequent GET
    a = core.start("t", "py", "resume-http")
    q0 = a["qids"][0]
    good0 = core.BANK[q0]["good"]
    assert client.post(f"/u/t/quiz/{a['id']}", data={"csrf": token, "action": "save", q0: good0}).status_code == 302
    resumed_html = client.get(f"/u/t/quiz/{a['id']}").get_data(as_text=True)
    assert "checked" in resumed_html
    dashboard_html = client.get("/u/t").get_data(as_text=True)
    assert "Session sauvegardée en cours" in dashboard_html
    assert f"/u/t/quiz/{a['id']}" in dashboard_html

    # 3. Exhausting last failed attempt creates no cert and PDF download returns 403
    client.post(f"/u/t/quiz/{a['id']}", data={"csrf": token, "action": "finish"})
    for _ in range(core.MAX_TRIES - 1):
        retry = core.start("t", "py")
        client.post(f"/u/t/quiz/{retry['id']}", data={"csrf": token, "action": "finish"})
    assert client.get("/u/t/certificat.pdf").status_code == 403
    assert "cert" not in core.load()["users"]["t"]
