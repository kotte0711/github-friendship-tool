import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).with_name("friendship_tool.sqlite3")


def now():
    return datetime.now(timezone.utc).isoformat()


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS developers (
                login TEXT PRIMARY KEY,
                profile_json TEXT NOT NULL,
                first_seen TEXT NOT NULL,
                contacted_at TEXT,
                contact_note TEXT
            )
        """)
        # Migrate databases created by earlier versions.
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(developers)")}
        if "contacted_at" not in cols:
            conn.execute("ALTER TABLE developers ADD COLUMN contacted_at TEXT")
        if "contact_note" not in cols:
            conn.execute("ALTER TABLE developers ADD COLUMN contact_note TEXT")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                login TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)


def save_developer(profile):
    login = profile.get("login")
    if not login:
        return
    with connect() as conn:
        conn.execute(
            "INSERT INTO developers(login, profile_json, first_seen) VALUES(?,?,?) "
            "ON CONFLICT(login) DO UPDATE SET profile_json=excluded.profile_json",
            (login, json.dumps(profile, ensure_ascii=False), now())
        )


def list_developers(email_only=False, contacted=None):
    sql = "SELECT d.profile_json, d.contacted_at, d.contact_note FROM developers d"
    clauses, args = [], []
    if contacted is True:
        clauses.append("d.contacted_at IS NOT NULL")
    elif contacted is False:
        clauses.append("d.contacted_at IS NULL")
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY d.login COLLATE NOCASE"
    with connect() as conn:
        rows = conn.execute(sql, args).fetchall()
    out = []
    for row in rows:
        profile = json.loads(row["profile_json"])
        profile["contacted_at"] = row["contacted_at"]
        profile["contact_note"] = row["contact_note"]
        if email_only and not (profile.get("email") or "").strip():
            continue
        out.append(profile)
    return out


def mark_contacted(login, note=""):
    with connect() as conn:
        conn.execute(
            "UPDATE developers SET contacted_at=?, contact_note=? WHERE login=?",
            (now(), note.strip(), login)
        )


def unmark_contacted(login):
    with connect() as conn:
        conn.execute(
            "UPDATE developers SET contacted_at=NULL, contact_note=NULL WHERE login=?",
            (login,)
        )


def save_draft(login, body):
    with connect() as conn:
        conn.execute(
            "INSERT INTO drafts(login, body, created_at) VALUES(?,?,?)",
            (login, body, now())
        )


def list_drafts():
    with connect() as conn:
        rows = conn.execute(
            "SELECT login AS Username, body AS Draft, created_at AS Created FROM drafts ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]
