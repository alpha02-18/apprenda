import pytest
import core

def test_verrou_et_certificats(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DB", tmp_path / "data.json")
    monkeypatch.setattr(core, "OUTBOX", tmp_path / "outbox")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    core.add_user("t", "Test", "t@example.com")
    core.set_lock("py", True)
    with pytest.raises(PermissionError):
        core.start("t", "py")
    core.set_lock("py", False)
    a = core.start("t", "py")
    core.answer("t", a["id"], {q: core.BANK[q]["good"] for q in a["qids"]}, finish=True)
    assert core.certify_module("py") == (1, 0)
    assert core.certify_module("py") == (0, 0)  # aucun doublon
