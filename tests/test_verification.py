import re

from apprenda import core, verification
from app import app


def post(c, url, **data):
    c.get("/login")
    with c.session_transaction() as s:
        data["csrf"] = s["csrf"]
    return c.post(url, data=data)


def test_inscription_avec_code(monkeypatch):
    sent = []
    verification.PENDING.clear()
    monkeypatch.setattr(core, "smtp_source", lambda: "env")
    monkeypatch.setattr(core, "deliver", sent.append)
    c = app.test_client()
    r = post(c, "/register", name="Test", email="t@test.com", password="secret123")
    assert r.location.endswith("/register/confirmer")
    assert core.login("t@test.com", "secret123") is None
    code = re.search(r"\d{6}", sent[0].get_body(("plain",)).get_content()).group()
    wrong = "000000" if code != "000000" else "111111"
    assert "Code incorrect" in post(c, "/register/confirmer", code=wrong).text
    assert post(c, "/register/confirmer", code=code).location.endswith("/app")
    assert core.login("t@test.com", "secret123")


def test_mot_de_passe_oublie(monkeypatch):
    sent = []
    verification.RESETS.clear()
    verification.REQUESTS.clear()
    monkeypatch.setattr(core, "smtp_source", lambda: "env")
    monkeypatch.setattr(core, "deliver", sent.append)
    core.add_user("x", "Test", "t@test.com", "ancien123")
    c = app.test_client()
    assert post(c, "/forgot", email="t@test.com").location.endswith("/reset")
    code = re.search(r"\d{6}", sent[0].get_content()).group()
    r = post(c, "/reset", code=code, password="nouveau123")
    assert r.location.endswith("/login")
    assert core.login("t@test.com", "ancien123") is None
    assert core.login("t@test.com", "nouveau123") == "x"

    assert post(c, "/forgot", email="inconnu@test.com").location.endswith("/reset")
    assert len(sent) == 1
