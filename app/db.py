"""
Database layer for the Notes API.

Why this file exists:
  - Keeps SQL/connection logic out of the HTTP handlers (main.py stays readable)
  - Adds a *wait-for-db* retry loop. In Kubernetes, the API pod and the Postgres pod
    start at the same time and in any order. If the API crashes because the DB was not
    ready yet, Kubernetes will restart it in a CrashLoopBackOff. Retrying is the correct
    fix, and it is one of the first "production" habits you should build.

Config comes from environment variables so the same image works locally, in compose,
in kind, and on EKS — no code changes.

Note on lazy engine creation:
  The engine is created on first use, not at import time. Importing this module therefore
  does not open sockets or require a database driver, which keeps unit tests fast and
  makes startup failures explicit instead of mysterious.
"""

import logging
import os
import time

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

log = logging.getLogger("notes-api.db")

# Example: postgresql+psycopg2://notes:notes@localhost:5432/notes
DEFAULT_URL = "postgresql+psycopg2://notes:notes@localhost:5432/notes"

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id         SERIAL PRIMARY KEY,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

_engine = None


def get_engine():
    """Create the SQLAlchemy engine once, on first use."""
    global _engine
    if _engine is None:
        url = os.getenv("DATABASE_URL", DEFAULT_URL)
        # Hide the password if we ever log this URL
        log.info("connecting to database: %s", url.rsplit("@", 1)[-1])
        _engine = create_engine(
            url,
            pool_pre_ping=True,   # verify a connection is alive before handing it out
            pool_size=5,
            max_overflow=10,
            pool_recycle=1800,    # recycle connections every 30 min
        )
    return _engine


def wait_for_db(max_attempts: int = 30, delay: float = 2.0) -> None:
    """Block until Postgres accepts connections, or give up after ~60s."""
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            log.info("database is reachable (attempt %s)", attempt)
            return
        except Exception as exc:  # noqa: BLE001 - we want to retry on anything
            last_error = exc
            log.warning(
                "database not ready (attempt %s/%s): %s — retrying in %ss",
                attempt, max_attempts, type(exc).__name__, delay,
            )
            time.sleep(delay)
    raise RuntimeError(f"database never became reachable: {last_error}")


def init_schema() -> None:
    """Create the table if it does not exist. Idempotent, so it is safe on every boot."""
    with get_engine().begin() as conn:
        conn.execute(text(SCHEMA))
    log.info("schema ready")


def ping() -> bool:
    """Used by /ready. Returns False instead of raising, because readiness must not crash."""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


def list_notes():
    with get_engine().connect() as conn:
        rows = conn.execute(
            text("SELECT id, title, body, created_at FROM notes ORDER BY id DESC")
        ).mappings().all()
    return [dict(r) for r in rows]


def create_note(title: str, body: str):
    with get_engine().begin() as conn:
        row = conn.execute(
            text(
                "INSERT INTO notes (title, body) VALUES (:title, :body) "
                "RETURNING id, title, body, created_at"
            ),
            {"title": title, "body": body},
        ).mappings().one()
    return dict(row)


def delete_note(note_id: int) -> bool:
    with get_engine().begin() as conn:
        result = conn.execute(text("DELETE FROM notes WHERE id = :id"), {"id": note_id})
    return result.rowcount > 0
