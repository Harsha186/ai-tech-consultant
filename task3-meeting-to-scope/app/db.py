import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "scope_builder.db"

def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            project_id TEXT PRIMARY KEY,
            client_name TEXT NOT NULL,
            title TEXT NOT NULL,
            approved_baseline_json TEXT,
            approved_by TEXT,
            approved_at TEXT,
            created_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS scope_revisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL,
            version_num INTEGER NOT NULL,
            meeting_label TEXT NOT NULL,
            transcript_text TEXT NOT NULL,
            output_json TEXT NOT NULL,
            diff_json TEXT,
            status TEXT DEFAULT 'pending_approval',
            approved_by TEXT,
            approved_at TEXT,
            latency_ms INTEGER NOT NULL,
            tokens_used TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()