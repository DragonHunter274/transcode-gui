import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = os.environ.get("DB_PATH", "/data/transcoder.db")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = _connect()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            source_path      TEXT    NOT NULL,
            output_path      TEXT,
            status           TEXT    NOT NULL DEFAULT 'pending',
            vmaf_target      REAL    NOT NULL DEFAULT 95.0,
            crf              REAL,
            encoding_progress REAL   DEFAULT 0.0,
            source_size      INTEGER,
            output_size      INTEGER,
            created_at       TEXT    NOT NULL,
            started_at       TEXT,
            completed_at     TEXT,
            error_message    TEXT,
            process_pid      INTEGER,
            log_tail         TEXT
        )
    """)
    conn.commit()
    conn.close()


def recover_interrupted_jobs():
    """Reset in-progress jobs back to pending on startup (handles container restarts)."""
    conn = _connect()
    conn.execute("""
        UPDATE jobs
        SET status = 'pending', process_pid = NULL, encoding_progress = 0, started_at = NULL
        WHERE status IN ('crf_searching', 'encoding')
    """)
    conn.commit()
    conn.close()


def get_all_jobs() -> list[dict]:
    conn = _connect()
    rows = conn.execute("""
        SELECT * FROM jobs
        ORDER BY
            CASE status
                WHEN 'encoding'      THEN 1
                WHEN 'crf_searching' THEN 2
                WHEN 'pending'       THEN 3
                WHEN 'done'          THEN 4
                WHEN 'failed'        THEN 5
                ELSE 6
            END,
            id ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_job(job_id: int) -> dict | None:
    conn = _connect()
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_job(source_path: str, vmaf_target: float = 95.0) -> dict:
    p = Path(source_path)
    source_size = p.stat().st_size if p.exists() else None
    now = datetime.now(timezone.utc).isoformat()
    conn = _connect()
    cur = conn.execute(
        "INSERT INTO jobs (source_path, vmaf_target, source_size, created_at) VALUES (?, ?, ?, ?)",
        (source_path, vmaf_target, source_size, now),
    )
    conn.commit()
    job_id = cur.lastrowid
    conn.close()
    return get_job(job_id)


def update_job(job_id: int, **kwargs):
    if not kwargs:
        return
    set_clause = ", ".join(f"{k} = ?" for k in kwargs)
    values = list(kwargs.values()) + [job_id]
    conn = _connect()
    conn.execute(f"UPDATE jobs SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()


def delete_job(job_id: int):
    conn = _connect()
    conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    conn.commit()
    conn.close()
