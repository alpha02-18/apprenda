"""Persistence layer supporting Supabase PostgreSQL (psycopg) and local JSON fallback."""
import atexit
import json
import os
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from apprenda import config

try:
    import psycopg
    from psycopg.types.json import Jsonb
except ImportError:  # pragma: no cover
    psycopg = None
    Jsonb = None

# Set to True in test fixtures to ensure tests never touch Supabase.
FORCE_JSON = False

_CONN = None
_LOCK = threading.RLock()

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    password TEXT,
    cert TEXT UNIQUE,
    cert_date TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY,
    uid TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    module TEXT NOT NULL,
    seed TEXT NOT NULL,
    qids JSONB NOT NULL,
    answers JSONB NOT NULL DEFAULT '{}'::jsonb,
    done BOOLEAN NOT NULL DEFAULT FALSE,
    passed BOOLEAN NOT NULL DEFAULT FALSE,
    score DOUBLE PRECISION,
    skills JSONB NOT NULL DEFAULT '{}'::jsonb,
    date TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_attempts_uid ON attempts(uid);

CREATE TABLE IF NOT EXISTS module_certificates (
    uid TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    module TEXT NOT NULL,
    cert_id TEXT UNIQUE NOT NULL,
    issued_date TEXT,
    PRIMARY KEY (uid, module)
);

CREATE TABLE IF NOT EXISTS module_locks (
    module TEXT PRIMARY KEY,
    locked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS message_threads (
    id TEXT PRIMARY KEY,
    uid TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject TEXT NOT NULL,
    unread_user BOOLEAN NOT NULL DEFAULT FALSE,
    unread_admin BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_message_threads_uid ON message_threads(uid);

CREATE TABLE IF NOT EXISTS message_batches (
    id TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    target TEXT NOT NULL,
    sender_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL REFERENCES message_threads(id) ON DELETE CASCADE,
    batch_id TEXT REFERENCES message_batches(id) ON DELETE SET NULL,
    sender_name TEXT NOT NULL,
    from_admin BOOLEAN NOT NULL,
    body TEXT NOT NULL,
    files JSONB NOT NULL DEFAULT '[]'::jsonb,
    email_status TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id, created_at);
CREATE INDEX IF NOT EXISTS idx_messages_batch ON messages(batch_id);

CREATE TABLE IF NOT EXISTS message_files (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    mime TEXT NOT NULL,
    size INTEGER NOT NULL,
    data BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE module_certificates ENABLE ROW LEVEL SECURITY;
ALTER TABLE module_locks ENABLE ROW LEVEL SECURITY;
ALTER TABLE message_threads ENABLE ROW LEVEL SECURITY;
ALTER TABLE message_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE message_files ENABLE ROW LEVEL SECURITY;
"""


def using_postgres(db_path=None):
    if FORCE_JSON or psycopg is None or not config.has_postgres_config():
        return False
    if db_path is None:
        return True
    return Path(db_path).resolve() == config.DEFAULT_DB_PATH.resolve()


def backend_label(db_path=None):
    return "PostgreSQL (Supabase)" if using_postgres(db_path) else "JSON local"


def _connect():
    kwargs = config.db_connect_kwargs()
    if not kwargs:
        raise RuntimeError("Configuration PostgreSQL manquante.")
    last_err = None
    for attempt in range(2):
        try:
            return psycopg.connect(**kwargs)
        except psycopg.OperationalError as e:
            last_err = e
            if attempt == 0:
                time.sleep(0.6)
    raise last_err


def _drop_conn():
    global _CONN
    conn = _CONN
    _CONN = None
    if conn is not None and not conn.closed:
        try:
            conn.close()
        except Exception:
            pass


def _ensure_conn():
    global _CONN
    if _CONN is None or _CONN.closed or _CONN.broken:
        _drop_conn()
        _CONN = _connect()
    return _CONN


def get_conn():
    with _LOCK:
        return _ensure_conn()


def close_all():
    with _LOCK:
        _drop_conn()


atexit.register(close_all)


def close_conn(exc=None):
    # Keep healthy warm connections alive across requests; rollback/drop only on errors.
    if exc is None:
        return
    with _LOCK:
        if _CONN is None:
            return
        if _CONN.closed or _CONN.broken:
            _drop_conn()
            return
        try:
            _CONN.rollback()
        except Exception:
            _drop_conn()


@contextmanager
def _pg_cursor():
    with _LOCK:
        conn = _ensure_conn()
        try:
            cur = conn.cursor()
        except (psycopg.OperationalError, psycopg.InterfaceError):
            _drop_conn()
            conn = _ensure_conn()
            cur = conn.cursor()
        try:
            with cur:
                yield cur
            conn.commit()
        except (psycopg.OperationalError, psycopg.InterfaceError):
            _drop_conn()
            raise
        except Exception:
            if not conn.closed and not conn.broken:
                try:
                    conn.rollback()
                except Exception:
                    _drop_conn()
            else:
                _drop_conn()
            raise


def init_schema(db_path=None):
    if not using_postgres(db_path):
        return False
    with _pg_cursor() as cur:
        cur.execute(SCHEMA_SQL)
    return True


def check_connection():
    """Safely verify live PostgreSQL connectivity without exposing credentials."""
    if not config.has_postgres_config() or psycopg is None:
        return False, "non configuré"
    try:
        with _pg_cursor() as cur:
            cur.execute("SELECT current_database(), current_user")
            dbname, dbuser = cur.fetchone()
        return True, f"{dbname} ({dbuser})"
    except Exception as e:
        return False, type(e).__name__


def _load_json(db_path):
    p = Path(db_path)
    if p.exists():
        return json.loads(p.read_text("utf-8"))
    return {"users": {}, "certs": {}, "locked": []}


def _save_json(db, db_path):
    p = Path(db_path)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
    tmp.write_text(json.dumps(db, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(p)


def load_all(db_path):
    if not using_postgres(db_path):
        return _load_json(db_path)
    try:
        return _load_postgres()
    except (psycopg.OperationalError, psycopg.InterfaceError):
        return _load_postgres()


def _load_postgres():
    users = {}
    certs = {}
    with _pg_cursor() as cur:
        cur.execute(
            """
            SELECT
                COALESCE((SELECT json_agg(row_to_json(u) ORDER BY u.created_at, u.id) FROM users u), '[]'::json),
                COALESCE((SELECT json_agg(row_to_json(a) ORDER BY a.created_at, a.id) FROM attempts a), '[]'::json),
                COALESCE((SELECT json_agg(row_to_json(mc) ORDER BY mc.module) FROM module_certificates mc), '[]'::json),
                COALESCE((SELECT json_agg(ml.module ORDER BY ml.module) FROM module_locks ml), '[]'::json)
            """
        )
        raw_users, raw_attempts, raw_mod_certs, raw_locks = cur.fetchone()

    for row in raw_users or []:
        rec = {
            "name": row["name"],
            "email": row["email"],
            "role": row["role"],
            "attempts": [],
            "password": row.get("password"),
        }
        if row.get("cert"):
            rec["cert"] = row["cert"]
            certs[row["cert"]] = row["id"]
        if row.get("cert_date"):
            rec["cert_date"] = row["cert_date"]
        users[row["id"]] = rec

    for row in raw_attempts or []:
        uid = row["uid"]
        if uid in users:
            users[uid]["attempts"].append({
                "id": row["id"],
                "module": row["module"],
                "seed": row["seed"],
                "qids": list(row.get("qids") or []),
                "answers": dict(row.get("answers") or {}),
                "done": bool(row.get("done")),
                "passed": bool(row.get("passed")),
                "score": row.get("score"),
                "skills": dict(row.get("skills") or {}),
                "date": row.get("date") or "",
            })

    for row in raw_mod_certs or []:
        uid = row["uid"]
        if uid in users:
            users[uid].setdefault("module_certs", {})[row["module"]] = row["cert_id"]
            if row.get("issued_date"):
                users[uid].setdefault("module_cert_dates", {})[row["module"]] = row["issued_date"]

    locked = list(raw_locks or [])
    return {"users": users, "certs": certs, "locked": locked}


def save_all(db, db_path):
    if not using_postgres(db_path):
        _save_json(db, db_path)
        return
    users = db.get("users", {})
    locked = sorted(set(db.get("locked", [])))
    with _pg_cursor() as cur:
        uids = list(users.keys())
        if uids:
            cur.execute("DELETE FROM users WHERE NOT (id = ANY(%s))", (uids,))
        else:
            cur.execute("DELETE FROM users")

        keep_attempt_ids = []
        keep_mod_certs = []
        for uid, u in users.items():
            cur.execute(
                """
                INSERT INTO users (id, name, email, role, password, cert, cert_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    email = EXCLUDED.email,
                    role = EXCLUDED.role,
                    password = EXCLUDED.password,
                    cert = EXCLUDED.cert,
                    cert_date = EXCLUDED.cert_date
                """,
                (
                    uid,
                    u["name"],
                    u["email"],
                    u.get("role", "user"),
                    u.get("password"),
                    u.get("cert"),
                    u.get("cert_date"),
                ),
            )
            for a in u.get("attempts", []):
                keep_attempt_ids.append(a["id"])
                cur.execute(
                    """
                    INSERT INTO attempts (id, uid, module, seed, qids, answers, done, passed, score, skills, date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        module = EXCLUDED.module,
                        seed = EXCLUDED.seed,
                        qids = EXCLUDED.qids,
                        answers = EXCLUDED.answers,
                        done = EXCLUDED.done,
                        passed = EXCLUDED.passed,
                        score = EXCLUDED.score,
                        skills = EXCLUDED.skills,
                        date = EXCLUDED.date
                    """,
                    (
                        a["id"],
                        uid,
                        a["module"],
                        a["seed"],
                        Jsonb(a["qids"]),
                        Jsonb(a["answers"]),
                        bool(a["done"]),
                        bool(a["passed"]),
                        a["score"],
                        Jsonb(a["skills"]),
                        a.get("date", ""),
                    ),
                )
            mod_dates = u.get("module_cert_dates") or {}
            for mid, cert_id in (u.get("module_certs") or {}).items():
                keep_mod_certs.append((uid, mid))
                cur.execute(
                    """
                    INSERT INTO module_certificates (uid, module, cert_id, issued_date)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (uid, module) DO UPDATE SET
                        cert_id = EXCLUDED.cert_id,
                        issued_date = EXCLUDED.issued_date
                    """,
                    (uid, mid, cert_id, mod_dates.get(mid)),
                )

        if keep_attempt_ids:
            cur.execute("DELETE FROM attempts WHERE NOT (id = ANY(%s))", (keep_attempt_ids,))
        else:
            cur.execute("DELETE FROM attempts")

        cur.execute("SELECT uid, module FROM module_certificates")
        keep_set = set(keep_mod_certs)
        for uid, mid in cur.fetchall():
            if (uid, mid) not in keep_set:
                cur.execute("DELETE FROM module_certificates WHERE uid = %s AND module = %s", (uid, mid))

        if locked:
            cur.execute("DELETE FROM module_locks WHERE NOT (module = ANY(%s))", (locked,))
            for mid in locked:
                cur.execute(
                    "INSERT INTO module_locks (module) VALUES (%s) ON CONFLICT (module) DO NOTHING",
                    (mid,),
                )
        else:
            cur.execute("DELETE FROM module_locks")


def _insert_user(uid, user, db_path):
    with _pg_cursor() as cur:
        cur.execute(
            """
            INSERT INTO users (id, name, email, role, password, cert, cert_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                uid,
                user["name"],
                user["email"],
                user.get("role", "user"),
                user.get("password"),
                user.get("cert"),
                user.get("cert_date"),
            ),
        )


def insert_user(uid, user, db_path):
    try:
        _insert_user(uid, user, db_path)
    except psycopg.errors.UniqueViolation:
        raise ValueError("Cette adresse e-mail est déjà utilisée.")


def _update_user(uid, name, email, db_path):
    with _pg_cursor() as cur:
        cur.execute("UPDATE users SET name = %s, email = %s WHERE id = %s", (name, email, uid))


def update_user(uid, name, email, db_path):
    try:
        _update_user(uid, name, email, db_path)
    except psycopg.errors.UniqueViolation:
        raise ValueError("Cette adresse e-mail est déjà utilisée.")


def update_password(uid, password_hash, db_path):
    with _pg_cursor() as cur:
        cur.execute("UPDATE users SET password = %s WHERE id = %s", (password_hash, uid))


def delete_user(uid, db_path):
    with _pg_cursor() as cur:
        cur.execute("DELETE FROM users WHERE id = %s", (uid,))


def insert_attempt(uid, attempt, db_path):
    with _pg_cursor() as cur:
        cur.execute(
            """
            INSERT INTO attempts (id, uid, module, seed, qids, answers, done, passed, score, skills, date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                attempt["id"],
                uid,
                attempt["module"],
                attempt["seed"],
                Jsonb(attempt["qids"]),
                Jsonb(attempt["answers"]),
                bool(attempt["done"]),
                bool(attempt["passed"]),
                attempt["score"],
                Jsonb(attempt["skills"]),
                attempt.get("date", ""),
            ),
        )


def update_attempt(attempt, db_path):
    with _pg_cursor() as cur:
        cur.execute(
            """
            UPDATE attempts
               SET answers = %s,
                   done = %s,
                   passed = %s,
                   score = %s,
                   skills = %s,
                   date = %s
             WHERE id = %s
            """,
            (
                Jsonb(attempt["answers"]),
                bool(attempt["done"]),
                bool(attempt["passed"]),
                attempt["score"],
                Jsonb(attempt["skills"]),
                attempt.get("date", ""),
                attempt["id"],
            ),
        )


def reset_unpassed_attempts(uid, passed_modules, db_path):
    with _pg_cursor() as cur:
        if passed_modules:
            cur.execute(
                "DELETE FROM attempts WHERE uid = %s AND NOT (module = ANY(%s))",
                (uid, list(passed_modules)),
            )
        else:
            cur.execute("DELETE FROM attempts WHERE uid = %s", (uid,))


def set_final_cert(uid, cert_id, cert_date, db_path):
    with _pg_cursor() as cur:
        cur.execute(
            "UPDATE users SET cert = %s, cert_date = %s WHERE id = %s",
            (cert_id, cert_date, uid),
        )


def insert_module_cert(uid, mid, cert_id, issued_date, db_path):
    with _pg_cursor() as cur:
        cur.execute(
            """
            INSERT INTO module_certificates (uid, module, cert_id, issued_date)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (uid, module) DO NOTHING
            """,
            (uid, mid, cert_id, issued_date),
        )


def set_lock(mid, locked, db_path):
    with _pg_cursor() as cur:
        if locked:
            cur.execute(
                "INSERT INTO module_locks (module) VALUES (%s) ON CONFLICT (module) DO NOTHING",
                (mid,),
            )
        else:
            cur.execute("DELETE FROM module_locks WHERE module = %s", (mid,))


def get_locked(db_path):
    if not using_postgres(db_path):
        return _load_json(db_path).get("locked", [])
    with _pg_cursor() as cur:
        cur.execute("SELECT module FROM module_locks ORDER BY module ASC")
        return [row[0] for row in cur.fetchall()]
