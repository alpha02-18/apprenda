import io
import smtplib

import pytest
from apprenda import core, message_store as store, messaging
from app import app

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


class FakeSMTP:
    sent = []
    refuse = set()

    def send_message(self, msg):
        if msg["To"] in self.refuse:
            raise smtplib.SMTPRecipientsRefused({msg["To"]: (550, b"no")})
        self.sent.append(msg)

    def quit(self):
        pass

    def close(self):
        pass


@pytest.fixture
def mail(monkeypatch):
    monkeypatch.setenv("SMTP_USERNAME", "enset@test.com")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")
    monkeypatch.setattr(core, "_open_smtp", lambda cfg: FakeSMTP())
    FakeSMTP.sent, FakeSMTP.refuse = [], set()
    return FakeSMTP


@pytest.fixture
def people(isolate_runtime):
    core.add_user("adm", "Admin", "admin@test.com", "secret123", "admin")
    core.add_user("u1", "Inès", "ines@test.com", "secret123")
    core.add_user("u2", "Omar", "omar@test.com", "secret123")
    core.add_user("u3", "Sara", "sara@test.com", "secret123")


def _login(email):
    client = app.test_client()
    client.get("/login")
    client.post("/login", data={"csrf": _csrf(client), "email": email, "password": "secret123"})
    return client


def _csrf(client):
    with client.session_transaction() as s:
        return s["csrf"]


def _post(client, url, **data):
    client.get("/messages")
    return client.post(url, data={"csrf": _csrf(client), **data}, content_type="multipart/form-data")


def _send(client, **data):
    return _post(client, "/messages/nouveau", **{"subject": "Info", "body": "Bonjour", "mode": "people", **data})


def test_admin_sends_to_one_person_with_attachment(people, mail):
    admin = _login("admin@test.com")
    res = _send(admin, to="u1", email="1", files=(io.BytesIO(PNG), "../photo.png"))
    assert res.status_code == 302
    assert [m["To"] for m in mail.sent] == ["ines@test.com"]
    parts = list(mail.sent[0].iter_attachments())
    assert parts[0].get_filename() == "photo.png" and parts[0].get_content() == PNG

    thread = store.list_threads(core.DB, "u1")[0]
    fid = store.get_thread(thread["id"], core.DB)[1][0]["files"][0]["id"]
    url = f"/messages/t/{thread['id']}/fichier/{fid}"
    ines = _login("ines@test.com")
    got = ines.get(url)
    assert got.data == PNG and got.mimetype == "image/png"
    omar = _login("omar@test.com")
    assert omar.get(url).status_code == 404
    assert omar.get(f"/messages/t/{thread['id']}").status_code == 404
    assert app.test_client().get(url).status_code == 302


def test_everyone_and_group_and_retry(people, mail):
    mail.refuse = {"omar@test.com"}
    admin = _login("admin@test.com")
    page = _send(admin, mode="all", email="1").location
    assert sorted(m["To"] for m in mail.sent) == ["ines@test.com", "sara@test.com"]
    assert "Relancer 1 e-mail" in admin.get(page).get_data(as_text=True)
    mail.refuse = set()
    _post(admin, page + "/relancer")
    assert len(mail.sent) == 3
    assert "Relancer" not in admin.get(page).get_data(as_text=True)

    core.start("u2", "py", "seed")
    uids, _label = messaging.resolve_recipients(core.load(), "group", group="status:in_progress")
    assert uids == ["u2"]


def test_conversation_and_unread(people):
    ines, admin = _login("ines@test.com"), _login("admin@test.com")
    url = _post(ines, "/messages/nouveau", subject="Question", body="<b>Aide</b>").location
    assert "1 conversation non lue" in admin.get("/admin").get_data(as_text=True)
    html = admin.get(url).get_data(as_text=True)
    assert "&lt;b&gt;Aide" in html and "<b>Aide" not in html
    assert "conversation non lue" not in admin.get("/admin").get_data(as_text=True)
    _post(admin, url, body="Voici la réponse")
    assert "Nouveau</span>" in ines.get("/messages").get_data(as_text=True)
    assert "Voici la réponse" in ines.get(url).get_data(as_text=True)


def test_learner_cannot_use_admin_actions(people, mail):
    admin, ines = _login("admin@test.com"), _login("ines@test.com")
    batch = _send(admin, to="u1").location
    tid = store.list_threads(core.DB, "u1")[0]["id"]
    assert ines.get(batch).status_code == 403
    assert _post(ines, f"/messages/t/{tid}/supprimer").status_code == 403
    _send(ines, mode="all", to="u2", email="1")
    assert store.list_threads(core.DB, "u2") == [] and mail.sent == []


def test_validation_and_limits(people, monkeypatch):
    admin, ines = _login("admin@test.com"), _login("ines@test.com")
    assert "Choisissez au moins un destinataire" in _send(admin).get_data(as_text=True)
    bad = _send(admin, to="u1", files=(io.BytesIO(b"MZ"), "virus.exe")).get_data(as_text=True)
    assert "Type de fichier non accepté" in bad and "Bonjour" in bad
    fake = _send(admin, to="u1", files=(io.BytesIO(b"<html>"), "photo.png")).get_data(as_text=True)
    assert "ne correspond pas" in fake
    big = _send(admin, to="u1", files=(io.BytesIO(b"%PDF-" + b"0" * messaging.MAX_FILE_SIZE), "a.pdf"))
    assert "dépasse 5 Mo" in big.get_data(as_text=True)
    many = [(io.BytesIO(PNG), f"{i}.png") for i in range(6)]
    assert "5 fichiers au maximum" in _send(admin, to="u1", files=many).get_data(as_text=True)
    huge = _send(admin, to="u1", files=(io.BytesIO(b"0" * (messaging.MAX_REQUEST_SIZE + 1)), "a.txt"))
    assert huge.status_code == 413
    assert "pas disponible" in _send(admin, to="u1", email="1").get_data(as_text=True)
    assert store.list_threads(core.DB, "u1") == []

    for _ in range(messaging.LIMITS["user"]["messages"]):
        assert _send(ines).status_code == 302
    assert "Trop de messages" in _send(ines).get_data(as_text=True)


def test_daily_email_limit(people, mail, monkeypatch):
    monkeypatch.setattr(messaging, "EMAILS_PER_DAY", 2)
    admin = _login("admin@test.com")
    assert "Limite de 2 e-mails" in _send(admin, mode="all", email="1").get_data(as_text=True)
    assert mail.sent == []


def test_deleting_removes_messages_and_files(people, isolate_runtime):
    admin = _login("admin@test.com")
    _send(admin, mode="all", files=(io.BytesIO(PNG), "a.png"))
    core.delete_user("u1")
    assert len(list((isolate_runtime / "uploads").iterdir())) == 1
    for uid in ("u2", "u3"):
        tid = store.list_threads(core.DB, uid)[0]["id"]
        assert _post(admin, f"/messages/t/{tid}/supprimer").status_code == 302
    assert list((isolate_runtime / "uploads").iterdir()) == []
    assert store.list_batches(core.DB) == []


def test_smtp_connection_failure_marks_emails_failed(people, mail, monkeypatch):
    def broken(cfg):
        raise smtplib.SMTPAuthenticationError(535, b"bad")
    monkeypatch.setattr(core, "_open_smtp", broken)
    admin = _login("admin@test.com")
    page = _send(admin, mode="all", email="1").location
    assert store.list_batches(core.DB)[0]["failed"] == 3
    assert "Relancer 3 e-mails" in admin.get(page).get_data(as_text=True)
