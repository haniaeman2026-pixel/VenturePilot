import json
import os
import sqlite3
from datetime import datetime, timezone
from app.config import settings

def now():
    return datetime.now(timezone.utc).isoformat()

def _connect():
    path = settings.database_path
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    with _connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY, idea TEXT NOT NULL, status TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL, payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
            agent TEXT NOT NULL, status TEXT NOT NULL, message TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id, id);
        CREATE TABLE IF NOT EXISTS knowledge_documents (
            id TEXT PRIMARY KEY, filename TEXT NOT NULL, stored_name TEXT NOT NULL,
            content_type TEXT, size_bytes INTEGER NOT NULL, status TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS share_links (
            token TEXT PRIMARY KEY, session_id TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
            role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
        );
        """)

def save_session(session_id, idea, status, payload):
    stamp = now()
    with _connect() as conn:
        conn.execute("""INSERT INTO sessions(session_id,idea,status,created_at,updated_at,payload)
        VALUES(?,?,?,?,?,?) ON CONFLICT(session_id) DO UPDATE SET
        status=excluded.status, updated_at=excluded.updated_at, payload=excluded.payload""",
        (session_id, idea, status, stamp, stamp, json.dumps(payload, ensure_ascii=False)))

def get_session(session_id):
    with _connect() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE session_id=?", (session_id,)).fetchone()
        return dict(row) if row else None

def list_sessions(limit=100, query=""):
    with _connect() as conn:
        if query:
            rows = conn.execute("""SELECT session_id,idea,status,created_at,updated_at
                FROM sessions WHERE idea LIKE ? ORDER BY updated_at DESC LIMIT ?""",
                (f"%{query}%", limit)).fetchall()
        else:
            rows = conn.execute("""SELECT session_id,idea,status,created_at,updated_at
                FROM sessions ORDER BY updated_at DESC LIMIT ?""", (limit,)).fetchall()
        return [dict(r) for r in rows]

def delete_session(session_id):
    with _connect() as conn:
        conn.execute("DELETE FROM share_links WHERE session_id=?", (session_id,))
        cur = conn.execute("DELETE FROM sessions WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM events WHERE session_id=?", (session_id,))
        return cur.rowcount > 0

def log_event(session_id, agent, status, message):
    with _connect() as conn:
        conn.execute("""INSERT INTO events(session_id,agent,status,message,created_at)
        VALUES(?,?,?,?,?)""", (session_id, agent, status, str(message)[:2000], now()))

def get_events(session_id):
    with _connect() as conn:
        rows = conn.execute("""SELECT agent,status,message,created_at FROM events
            WHERE session_id=? ORDER BY id""", (session_id,)).fetchall()
        return [dict(r) for r in rows]

def add_document(doc):
    with _connect() as conn:
        conn.execute("""INSERT INTO knowledge_documents
            (id,filename,stored_name,content_type,size_bytes,status,created_at)
            VALUES(?,?,?,?,?,?,?)""",
            (doc["id"],doc["filename"],doc["stored_name"],doc.get("content_type"),
             doc["size_bytes"],doc.get("status","indexed"),now()))

def list_documents():
    with _connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT id,filename,content_type,size_bytes,status,created_at FROM knowledge_documents ORDER BY created_at DESC"
        ).fetchall()]

def get_document(doc_id):
    with _connect() as conn:
        row = conn.execute("SELECT * FROM knowledge_documents WHERE id=?", (doc_id,)).fetchone()
        return dict(row) if row else None

def delete_document(doc_id):
    with _connect() as conn:
        cur = conn.execute("DELETE FROM knowledge_documents WHERE id=?", (doc_id,))
        return cur.rowcount > 0

def create_share(token, session_id):
    with _connect() as conn:
        conn.execute("INSERT OR REPLACE INTO share_links(token,session_id,created_at) VALUES(?,?,?)",
                     (token,session_id,now()))

def get_shared(token):
    with _connect() as conn:
        row = conn.execute("""SELECT s.* FROM sessions s JOIN share_links l
            ON s.session_id=l.session_id WHERE l.token=?""", (token,)).fetchone()
        return dict(row) if row else None


def add_chat_message(session_id, role, content):
    with _connect() as conn:
        conn.execute("INSERT INTO chat_messages(session_id,role,content,created_at) VALUES(?,?,?,?)",
                     (session_id, role, content[:12000], now()))

def list_chat_messages(session_id):
    with _connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT role,content,created_at FROM chat_messages WHERE session_id=? ORDER BY id",
            (session_id,)).fetchall()]
