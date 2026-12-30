"""Shared pytest fixtures isolating all tests from Supabase and real SMTP."""
import pytest
from apprenda import core, database, messaging, verification


@pytest.fixture(autouse=True)
def isolate_runtime(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "FORCE_JSON", True)
    monkeypatch.setattr(core, "DB", tmp_path / "data.json")
    monkeypatch.setattr(core, "OUTBOX", tmp_path / "outbox")
    monkeypatch.setattr(messaging, "ASYNC_EMAIL", False)
    core.reset_login_limits()
    monkeypatch.setattr(core, "ASYNC_MAIL", False)
    messaging.reset_limits()
    for store in (verification.PENDING, verification.RESETS, verification.REQUESTS, verification.SENDS):
        store.clear()
    for var in ("SMTP_HOST", "SMTP_PORT", "SMTP_USE_TLS", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM"):
        monkeypatch.delenv(var, raising=False)
    return tmp_path
