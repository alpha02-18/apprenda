import pytest
import core

@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DB", tmp_path / "data.json")
    monkeypatch.setattr(core, "OUTBOX", tmp_path / "outbox")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    core.add_user("t", "Test", "t@example.com")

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
