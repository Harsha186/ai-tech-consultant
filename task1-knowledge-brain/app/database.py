import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "knowledge_brain.db"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    cur = conn.cursor()

    # 1. Resumable crawl manifest + change/deletion detection
    cur.execute("""
        CREATE TABLE IF NOT EXISTS crawl_manifest (
            url TEXT PRIMARY KEY,
            lastmod TEXT,
            content_hash TEXT,
            title TEXT,
            status TEXT DEFAULT 'pending', -- pending | completed | failed | removed
            retry_count INTEGER DEFAULT 0,
            error_message TEXT,
            is_active INTEGER DEFAULT 1,
            updated_at TEXT
        )
    """)

    # 2. Human escalation tasks when RAG lacks sufficient evidence
    cur.execute("""
        CREATE TABLE IF NOT EXISTS escalations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            context_summary TEXT,
            reason TEXT,
            status TEXT DEFAULT 'open', -- open | resolved
            expert_answer TEXT,
            resolved_by TEXT,
            created_at TEXT,
            resolved_at TEXT
        )
    """)

    # 3. Versioned expert knowledge records fed back into retrieval
    cur.execute("""
        CREATE TABLE IF NOT EXISTS expert_knowledge (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            escalation_id INTEGER,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            source_note TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TEXT,
            FOREIGN KEY (escalation_id) REFERENCES escalations(id)
        )
    """)

    conn.commit()
    conn.close()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()