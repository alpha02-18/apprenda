"""Stockage des conversations, envois groupés et pièces jointes (PostgreSQL ou JSON local)."""
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from apprenda import database

_LOCK = threading.RLock()


def now():
    return datetime.now(timezone.utc)


def _paths(db_path):
    base = Path(db_path)
    return base.with_name("messages.json"), base.with_name("uploads")


def _read(db_path):
    f, _ = _paths(db_path)
    if f.exists():
        return json.loads(f.read_text("utf-8"))
    return {"threads": {}, "messages": [], "batches": {}, "files": {}}


def _write(data, db_path):
    f, _ = _paths(db_path)
    tmp = f.with_name(f".{f.name}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(f)


def _dt(value):
    return datetime.fromisoformat(value) if isinstance(value, str) else value


def _rows(cur):
    names = [c.name for c in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def _purge_json(data, db_path):
    kept = {f["id"] for m in data["messages"] for f in m["files"]}
    batches = {m["batch_id"] for m in data["messages"] if m["batch_id"]}
    data["batches"] = {k: b for k, b in data["batches"].items() if k in batches}
    _, folder = _paths(db_path)
    for fid in [k for k in data["files"] if k not in kept]:
        del data["files"][fid]
        (folder / fid).unlink(missing_ok=True)


def _purge_pg(cur):
    cur.execute("DELETE FROM message_batches b WHERE NOT EXISTS (SELECT 1 FROM messages m WHERE m.batch_id = b.id)")
    cur.execute(
        """
        DELETE FROM message_files f WHERE NOT EXISTS (
            SELECT 1 FROM messages m WHERE m.files @> jsonb_build_array(jsonb_build_object('id', f.id))
        )
        """
    )


def add_messages(messages, db_path, threads=(), batch=None, files=()):
    if not database.using_postgres(db_path):
        with _LOCK:
            data = _read(db_path)
            _, folder = _paths(db_path)
            if files:
                folder.mkdir(exist_ok=True)
            for f in files:
                (folder / f["id"]).write_bytes(f["data"])
                data["files"][f["id"]] = {k: f[k] for k in ("id", "name", "mime", "size")}
            if batch:
                data["batches"][batch["id"]] = {**batch, "created_at": batch["created_at"].isoformat()}
            for t in threads:
                data["threads"][t["id"]] = {
                    **t, "unread_user": False, "unread_admin": False,
                    "updated_at": t["created_at"].isoformat(), "created_at": t["created_at"].isoformat(),
                }
            for m in messages:
                data["messages"].append({**m, "created_at": m["created_at"].isoformat()})
                thread = data["threads"][m["thread_id"]]
                thread["updated_at"] = m["created_at"].isoformat()
                thread["unread_user" if m["from_admin"] else "unread_admin"] = True
            _write(data, db_path)
        return
    with database._pg_cursor() as cur:
        for f in files:
            cur.execute(
                "INSERT INTO message_files (id, name, mime, size, data) VALUES (%s, %s, %s, %s, %s)",
                (f["id"], f["name"], f["mime"], f["size"], f["data"]),
            )
        if batch:
            cur.execute(
                "INSERT INTO message_batches (id, subject, target, sender_name, created_at) VALUES (%s, %s, %s, %s, %s)",
                (batch["id"], batch["subject"], batch["target"], batch["sender_name"], batch["created_at"]),
            )
        if threads:
            cur.executemany(
                "INSERT INTO message_threads (id, uid, subject, created_at, updated_at) VALUES (%s, %s, %s, %s, %s)",
                [(t["id"], t["uid"], t["subject"], t["created_at"], t["created_at"]) for t in threads],
            )
        cur.executemany(
            """
            INSERT INTO messages (id, thread_id, batch_id, sender_name, from_admin, body, files, email_status, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (m["id"], m["thread_id"], m["batch_id"], m["sender_name"], m["from_admin"], m["body"],
                 database.Jsonb(m["files"]), m["email_status"], m["created_at"])
                for m in messages
            ],
        )
        cur.executemany(
            """
            UPDATE message_threads
               SET updated_at = %s, unread_user = unread_user OR %s, unread_admin = unread_admin OR %s
             WHERE id = %s
            """,
            [(m["created_at"], m["from_admin"], not m["from_admin"], m["thread_id"]) for m in messages],
        )


def list_threads(db_path, uid=None):
    if not database.using_postgres(db_path):
        data = _read(db_path)
        grouped = {}
        for m in data["messages"]:
            grouped.setdefault(m["thread_id"], []).append(m)
        out = []
        for tid, t in data["threads"].items():
            msgs = grouped.get(tid, [])
            if not msgs or (uid is not None and t["uid"] != uid):
                continue
            if uid is None and all(m["from_admin"] for m in msgs):
                continue
            last = msgs[-1]
            out.append({
                **t, "updated_at": _dt(t["updated_at"]), "last_body": last["body"],
                "last_from_admin": last["from_admin"], "message_count": len(msgs),
                "has_files": any(m["files"] for m in msgs),
            })
        return sorted(out, key=lambda t: t["updated_at"], reverse=True)
    where = "t.uid = %s" if uid is not None else (
        "EXISTS (SELECT 1 FROM messages x WHERE x.thread_id = t.id AND NOT x.from_admin)"
    )
    with database._pg_cursor() as cur:
        cur.execute(
            f"""
            SELECT t.id, t.uid, t.subject, t.unread_user, t.unread_admin, t.updated_at,
                   last.body AS last_body, last.from_admin AS last_from_admin,
                   agg.message_count, agg.has_files
              FROM message_threads t
              JOIN LATERAL (
                  SELECT left(body, 200) AS body, from_admin FROM messages
                   WHERE thread_id = t.id ORDER BY created_at DESC, id DESC LIMIT 1
              ) last ON TRUE
              JOIN LATERAL (
                  SELECT count(*) AS message_count, bool_or(jsonb_array_length(files) > 0) AS has_files
                    FROM messages WHERE thread_id = t.id
              ) agg ON TRUE
             WHERE {where}
             ORDER BY t.updated_at DESC
            """,
            (uid,) if uid is not None else (),
        )
        return _rows(cur)


def get_thread(tid, db_path):
    if not database.using_postgres(db_path):
        data = _read(db_path)
        thread = data["threads"].get(tid)
        if not thread:
            return None, []
        return dict(thread), [
            {**m, "created_at": _dt(m["created_at"])} for m in data["messages"] if m["thread_id"] == tid
        ]
    with database._pg_cursor() as cur:
        cur.execute("SELECT * FROM message_threads WHERE id = %s", (tid,))
        found = _rows(cur)
        if not found:
            return None, []
        cur.execute("SELECT * FROM messages WHERE thread_id = %s ORDER BY created_at, id", (tid,))
        return found[0], _rows(cur)


def mark_read(tid, admin, db_path):
    column = "unread_admin" if admin else "unread_user"
    if not database.using_postgres(db_path):
        with _LOCK:
            data = _read(db_path)
            data["threads"][tid][column] = False
            _write(data, db_path)
        return
    with database._pg_cursor() as cur:
        cur.execute(f"UPDATE message_threads SET {column} = FALSE WHERE id = %s", (tid,))


def count_unread(db_path, uid=None):
    if not database.using_postgres(db_path):
        threads = _read(db_path)["threads"].values()
        if uid is None:
            return sum(1 for t in threads if t["unread_admin"])
        return sum(1 for t in threads if t["uid"] == uid and t["unread_user"])
    with database._pg_cursor() as cur:
        if uid is None:
            cur.execute("SELECT count(*) FROM message_threads WHERE unread_admin")
        else:
            cur.execute("SELECT count(*) FROM message_threads WHERE uid = %s AND unread_user", (uid,))
        return cur.fetchone()[0]


def delete_threads(db_path, tid=None, uid=None):
    if not database.using_postgres(db_path):
        with _LOCK:
            data = _read(db_path)
            gone = {k for k, t in data["threads"].items() if k == tid or (uid is not None and t["uid"] == uid)}
            if not gone:
                return
            data["threads"] = {k: t for k, t in data["threads"].items() if k not in gone}
            data["messages"] = [m for m in data["messages"] if m["thread_id"] not in gone]
            _purge_json(data, db_path)
            _write(data, db_path)
        return
    with database._pg_cursor() as cur:
        if tid is not None:
            cur.execute("DELETE FROM message_threads WHERE id = %s", (tid,))
        if uid is not None:
            cur.execute("DELETE FROM message_threads WHERE uid = %s", (uid,))
        _purge_pg(cur)


def list_batches(db_path):
    if not database.using_postgres(db_path):
        data = _read(db_path)
        out = []
        for bid, b in data["batches"].items():
            msgs = [m for m in data["messages"] if m["batch_id"] == bid]
            out.append({
                **b, "created_at": _dt(b["created_at"]), "total": len(msgs),
                "emails": sum(1 for m in msgs if m["email_status"]),
                "sent": sum(1 for m in msgs if m["email_status"] == "sent"),
                "failed": sum(1 for m in msgs if m["email_status"] == "failed"),
            })
        return sorted(out, key=lambda b: b["created_at"], reverse=True)
    with database._pg_cursor() as cur:
        cur.execute(
            """
            SELECT b.*, count(m.id) AS total,
                   count(m.id) FILTER (WHERE m.email_status <> '') AS emails,
                   count(m.id) FILTER (WHERE m.email_status = 'sent') AS sent,
                   count(m.id) FILTER (WHERE m.email_status = 'failed') AS failed
              FROM message_batches b JOIN messages m ON m.batch_id = b.id
             GROUP BY b.id ORDER BY b.created_at DESC
            """
        )
        return _rows(cur)


def get_batch(bid, db_path):
    if not database.using_postgres(db_path):
        data = _read(db_path)
        batch = data["batches"].get(bid)
        if not batch:
            return None, []
        return {**batch, "created_at": _dt(batch["created_at"])}, [
            {**m, "uid": data["threads"][m["thread_id"]]["uid"]}
            for m in data["messages"] if m["batch_id"] == bid
        ]
    with database._pg_cursor() as cur:
        cur.execute("SELECT * FROM message_batches WHERE id = %s", (bid,))
        found = _rows(cur)
        if not found:
            return None, []
        cur.execute(
            "SELECT m.*, t.uid FROM messages m JOIN message_threads t ON t.id = m.thread_id WHERE m.batch_id = %s",
            (bid,),
        )
        return found[0], _rows(cur)


def set_email_status(mid, status, db_path):
    if not database.using_postgres(db_path):
        with _LOCK:
            data = _read(db_path)
            for m in data["messages"]:
                if m["id"] == mid:
                    m["email_status"] = status
            _write(data, db_path)
        return
    with database._pg_cursor() as cur:
        cur.execute("UPDATE messages SET email_status = %s WHERE id = %s", (status, mid))


def emails_since(moment, db_path):
    if not database.using_postgres(db_path):
        return sum(
            1 for m in _read(db_path)["messages"]
            if m["email_status"] in ("pending", "sent") and _dt(m["created_at"]) >= moment
        )
    with database._pg_cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM messages WHERE email_status IN ('pending', 'sent') AND created_at >= %s",
            (moment,),
        )
        return cur.fetchone()[0]


def get_file(fid, db_path):
    if not database.using_postgres(db_path):
        meta = _read(db_path)["files"].get(fid)
        path = _paths(db_path)[1] / fid
        if not meta or not path.exists():
            return None
        return {**meta, "data": path.read_bytes()}
    with database._pg_cursor() as cur:
        cur.execute("SELECT id, name, mime, size, data FROM message_files WHERE id = %s", (fid,))
        found = _rows(cur)
    if not found:
        return None
    return {**found[0], "data": bytes(found[0]["data"])}
