import json
import pytest
from apprenda import core, symbolic
from app import app


def _csrf(client):
    client.get("/login")
    with client.session_transaction() as s:
        return s["csrf"]


def _login(client, email, password="secret123"):
    token = _csrf(client)
    return client.post("/login", data={"csrf": token, "email": email, "password": password})


def test_seed_demo_ten_learners_all_have_attempts(isolate_runtime):
    core.seed_demo()
    db = core.load()
    learners = core.learners(db)
    assert len(learners) == 10
    for uid in [f"u{i}" for i in range(10)]:
        assert uid in learners
        assert len(learners[uid]["attempts"]) >= 1

    # u0 has passed py and saved partial data session
    assert core.passed(learners["u0"], "py") is True
    assert core.status(learners["u0"], "data") == "en cours"
    assert core.status(learners["u0"], "cf") == "verrouillé"

    # u2 exhausted all 3 tries on py without cert
    assert core.status(learners["u2"], "py") == "épuisé"
    assert "cert" not in learners["u2"]

    # u7 and u9 are certified with unique IDs
    assert learners["u7"]["cert"].startswith("CERT-")
    assert learners["u9"]["cert"].startswith("CERT-")
    assert learners["u7"]["cert"] != learners["u9"]["cert"]


def test_analytics_and_exports(isolate_runtime):
    core.seed_demo()
    db = core.load()
    stats = core.analytics(db)
    assert stats["total_learners"] == 10
    assert stats["certified_count"] == 2
    assert stats["completed_attempts"] >= 10
    assert len(stats["by_module"]) == len(core.MODULES)
    assert len(stats["by_skill"]) > 0
    # Skills sorted ascending by pct
    pcts = [s["pct"] for s in stats["by_skill"]]
    assert pcts == sorted(pcts)

    # JSON export omits password hashes
    raw_json = core.report_json(db["users"]["u7"]).decode("utf-8")
    assert "password" not in raw_json.lower()
    data = json.loads(raw_json)
    assert data["learner"]["name"] == "Nour"
    assert data["certificates"]["final"]["id"] == db["users"]["u7"]["cert"]
    assert len(data["attempts"]) == 3

    # Global CSV escapes formula injection
    core.add_user("inj", "=1+1", "inj@test.com", "secret123")
    global_csv = core.global_report_csv(core.load()).decode("utf-8-sig")
    assert "'=1+1" in global_csv
    assert "Nour" in global_csv


def test_symbolic_evaluate_and_security():
    assert symbolic.evaluate("x*exp(x)", "diff")["result"] == "(x + 1)*exp(x)"
    assert symbolic.evaluate("2*x", "integrate")["result"] == "x**2 + C"
    assert symbolic.evaluate("(x+1)**2", "expand")["result"] == "x**2 + 2*x + 1"
    assert symbolic.evaluate("x**2 - 9", "factor")["result"] == "(x - 3)*(x + 3)"
    assert symbolic.evaluate("x**2 - 5*x + 6", "solve")["result"] == "2, 3"
    assert symbolic.evaluate("sin(x)", "diff")["result"] == "cos(x)"
    assert symbolic.evaluate("x^2", "diff")["result"] == "2*x"

    for payload in (
        "__import__('os').system('echo hi')",
        "9**9**9",
        "(1).__class__",
        "open('/etc/passwd')",
        "x; 1",
        "x = 2",
        "y + 1",
        "x**100",
    ):
        with pytest.raises(ValueError):
            symbolic.evaluate(payload, "diff")


def test_new_routes_verifier_sympy_exports_admin_and_outbox(isolate_runtime):
    core.seed_demo()
    core.add_user("adm", "Admin", "admin@test.com", "secret123", "admin")
    db = core.load()
    nour_cert = db["users"]["u7"]["cert"]
    core.ensure_accounts()
    # Create an outbox file to verify queue display
    outbox = isolate_runtime / "outbox"
    outbox.mkdir(exist_ok=True)
    (outbox / "CERT-TEST.eml").write_text("To: nour@example.com\nSubject: Votre certificat\n\nBravo", "utf-8")

    client = app.test_client()

    # Certificate verifier workflow removed
    assert client.get("/verifier").status_code == 404
    home_html = client.get("/").get_data(as_text=True)
    assert "Vérifier un certificat" not in home_html
    assert "Plateforme Python" not in home_html
    assert "PLATEFORME" not in home_html
    assert "Commencer le cours pour avoir votre certificat" in home_html

    # Learner RBAC: cannot access global admin CSV or another learner's JSON
    _login(client, "amine@example.com", "demo1234")
    u0_html = client.get("/u/u0").get_data(as_text=True)
    assert "Commencer le cours pour avoir votre certificat" in u0_html
    assert "Vérifier un certificat" not in u0_html
    assert "Plateforme Python" not in u0_html
    assert client.get("/u/u0/bilan.json").status_code == 200
    assert client.get("/u/u7/bilan.json").status_code == 403
    assert client.get("/admin/bilan-global.csv").status_code == 403

    # Certified learner Nour sees download label
    _login(client, "nour@example.com", "demo1234")
    u7_html = client.get("/u/u7").get_data(as_text=True)
    assert "Télécharger le certificat (PDF)" in u7_html
    assert nour_cert in u7_html

    # SymPy interactive lab (with CSRF)
    _login(client, "amine@example.com", "demo1234")
    token = _csrf(client)
    sym_res = client.post("/u/u0/sympy", data={"csrf": token, "expr": "x*exp(x)", "op": "diff"})
    assert sym_res.status_code == 200
    assert "(x + 1)*exp(x)" in sym_res.get_data(as_text=True)

    # Review page displays weighted score fraction and skill feedback
    u0_py_aid = db["users"]["u0"]["attempts"][0]["id"]
    rev_html = client.get(f"/u/u0/review/{u0_py_aid}").get_data(as_text=True)
    assert "Note pondérée" in rev_html
    assert "Retour par compétence" in rev_html
    assert "Acquise" in rev_html

    # Admin analytics dashboard, global CSV, and email queue viewer
    _login(client, "admin@test.com", "secret123")
    adm_html = client.get("/admin").get_data(as_text=True)
    assert "Analyse des performances" in adm_html
    assert "Performance par module" in adm_html
    assert "Maîtrise par compétence" in adm_html

    csv_res = client.get("/admin/bilan-global.csv")
    assert csv_res.status_code == 200
    assert "Nour" in csv_res.get_data(as_text=True)

    gmail_html = client.get("/admin/gmail").get_data(as_text=True)
    assert "Votre certificat" in gmail_html
    assert "nour@example.com" in gmail_html
    assert "En attente" in gmail_html

    # Regression check: no internal/infrastructure jargon in rendered HTML
    forbidden = ("PostgreSQL", "Supabase", "SMTP", ".env", "data.json", "outbox/", ".eml", "SymPy")
    _login(client, "amine@example.com", "demo1234")
    pages = {
        "/": app.test_client().get("/").get_data(as_text=True),
        "/u/u0": client.get("/u/u0").get_data(as_text=True),
        "/u/u0/sympy": client.get("/u/u0/sympy").get_data(as_text=True),
        "/admin": adm_html,
        "/admin/gmail": gmail_html,
    }
    for path, html in pages.items():
        for word in forbidden:
            assert word not in html, f"Found technical jargon '{word}' on {path}"
