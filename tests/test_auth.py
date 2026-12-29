import pytest
from apprenda import core
from app import app


@pytest.fixture
def client(isolate_runtime):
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


def test_login_rate_limit(client, monkeypatch):
    now = [1_000_000.0]
    monkeypatch.setattr(core.time, "time", lambda: now[0])

    client.get("/login")
    with client.session_transaction() as s:
        token = s["csrf"]

    def post_login(email, password):
        return client.post(
            "/login",
            data={"csrf": token, "email": email, "password": password},
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        )

    # 1. First LOGIN_MAX_ATTEMPTS - 1 wrong attempts warn with remaining count
    for i in range(1, core.LOGIN_MAX_ATTEMPTS):
        res = post_login("un@test.com", "wrong")
        assert res.status_code == 200
        remaining = core.LOGIN_MAX_ATTEMPTS - i
        assert f"reste {remaining} tentative" in res.get_data(as_text=True)

    # 2. The LOGIN_MAX_ATTEMPTS-th wrong attempt locks with 429 + Retry-After
    locked = post_login("un@test.com", "wrong")
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0
    assert "Trop de tentatives" in locked.get_data(as_text=True)

    # 3. Correct password during lockout still returns 429 and does not sign in
    blocked = post_login("un@test.com", "secret123")
    assert blocked.status_code == 429
    assert "Trop de tentatives" in blocked.get_data(as_text=True)

    # 4. Another user can still log in cleanly
    other = post_login("deux@test.com", "secret123")
    assert other.status_code == 302
    assert other.headers["Location"].endswith("/app")

    # Refresh CSRF token after session.clear() in open_session
    client.get("/login")
    with client.session_transaction() as s:
        token = s["csrf"]

    # 5. Advancing past LOGIN_WINDOW unlocks un@test.com and successful login resets counter
    now[0] += core.LOGIN_WINDOW + 1
    ok = post_login("un@test.com", "secret123")
    assert ok.status_code == 302
    assert ok.headers["Location"].endswith("/app")
    assert core.login_retry_after("un@test.com", "127.0.0.1") == 0

    client.get("/login")
    with client.session_transaction() as s:
        token = s["csrf"]
    one_fail = post_login("un@test.com", "wrong")
    assert one_fail.status_code == 200
    assert f"reste {core.LOGIN_MAX_ATTEMPTS - 1} tentative" in one_fail.get_data(as_text=True)

    # 6. Exceeding LOGIN_IP_MAX_ATTEMPTS across distinct emails from one IP returns 429
    now[0] += core.LOGIN_WINDOW + 1
    for i in range(core.LOGIN_IP_MAX_ATTEMPTS - 1):
        res = post_login(f"spray{i}@test.com", "wrong")
        assert res.status_code == 200
    ip_locked = post_login("spray-last@test.com", "wrong")
    assert ip_locked.status_code == 429
    assert int(ip_locked.headers["Retry-After"]) > 0
    assert post_login("deux@test.com", "secret123").status_code == 429
