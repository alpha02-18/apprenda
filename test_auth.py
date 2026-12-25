import pytest
import core
from app import app

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DB", tmp_path / "data.json")
    core.add_user("a", "Admin", "admin@test.com", "secret123", "admin")
    core.add_user("u1", "Un", "un@test.com", "secret123")
    core.add_user("u2", "Deux", "deux@test.com", "secret123")
    return app.test_client()

def signin(c, email):
    c.get("/login")
    with c.session_transaction() as s:
        token = s["csrf"]
    return c.post("/login", data={"csrf": token, "email": email, "password": "secret123"})

def test_anonyme_et_csrf(client):
    assert client.get("/u/u1").status_code == 302
    assert client.post("/login", data={}).status_code == 400

def test_apprenant_isole(client):
    signin(client, "un@test.com")
    assert client.get("/u/u1").status_code == 200
    assert client.get("/u/u2/bilan.csv").status_code == 403
    assert client.get("/admin").status_code == 403

def test_admin(client):
    signin(client, "admin@test.com")
    assert client.get("/admin").status_code == 200
    assert client.get("/u/u2").status_code == 200
