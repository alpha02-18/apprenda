from apprenda import config, core, create_app, database


def test_db_connect_kwargs_preserves_special_chars(monkeypatch):
    monkeypatch.setenv("DB_HOST", "db.example.com")
    monkeypatch.setenv("DB_PORT", "5432")
    monkeypatch.setenv("DB_NAME", "postgres")
    monkeypatch.setenv("DB_USER", "postgres.ref")
    monkeypatch.setenv("DB_PASSWORD", "Secret@With:Chars/2026")
    monkeypatch.setenv("DB_SSLMODE", "require")

    kwargs = config.db_connect_kwargs()
    assert kwargs["host"] == "db.example.com"
    assert kwargs["port"] == 5432
    assert kwargs["dbname"] == "postgres"
    assert kwargs["user"] == "postgres.ref"
    assert kwargs["password"] == "Secret@With:Chars/2026"
    assert kwargs["sslmode"] == "require"
    assert kwargs["prepare_threshold"] is None


def test_smtp_env_config_integrates_with_core(monkeypatch):
    assert config.smtp_env_config() is None
    assert core.smtp_source() is None
    assert core.gmail_address() is None

    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    monkeypatch.setenv("SMTP_USERNAME", "enset@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setenv("SMTP_FROM", "ENSET <enset@gmail.com>")

    cfg = config.smtp_env_config()
    assert cfg["username"] == "enset@gmail.com"
    assert cfg["password"] == "abcdefghijklmnop"
    assert cfg["from_addr"] == "ENSET <enset@gmail.com>"
    assert core.smtp_source() == "env"
    assert core.gmail_address() == "enset@gmail.com"


def test_using_postgres_disabled_in_tests(isolate_runtime, monkeypatch):
    assert database.using_postgres(isolate_runtime / "data.json") is False
    monkeypatch.setattr(database, "FORCE_JSON", False)
    assert database.using_postgres(isolate_runtime / "data.json") is False


def test_error_500_does_not_leak_secrets(isolate_runtime, monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", "TOP-SECRET-DB-PASS-999")
    core.add_user("u1", "Test", "t@test.com", "secret123")
    test_app = create_app()
    test_app.config["PROPAGATE_EXCEPTIONS"] = False

    @test_app.get("/boom")
    def boom():
        raise RuntimeError("Leak test TOP-SECRET-DB-PASS-999")

    client = test_app.test_client()
    client.get("/login")
    with client.session_transaction() as s:
        token = s["csrf"]
    client.post("/login", data={"csrf": token, "email": "t@test.com", "password": "secret123"})

    res = client.get("/boom")
    assert res.status_code == 500
    body = res.get_data(as_text=True)
    assert "TOP-SECRET-DB-PASS-999" not in body
    assert "Erreur interne" in body


def test_static_assets_served_after_refactor():
    client = create_app().test_client()
    css = client.get("/static/style.css")
    js = client.get("/static/app.js")
    assert css.status_code == 200
    assert js.status_code == 200
    assert "text/css" in css.content_type
