"""SQLite persistence for observation sessions."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from backend.app.config import SESSION_DB_PATH


SESSION_STATUSES = {
    "created",
    "processing",
    "completed",
    "failed",
    "closed",
}

SESSION_SOURCE_TYPES = {
    "live_camera",
    "uploaded_video",
}


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    """Create a SQLite connection with dictionary-like rows."""
    database_path = Path(SESSION_DB_PATH)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        database_path,
        timeout=30,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database() -> None:
    """Create the session table if it does not exist."""
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                source_type TEXT NOT NULL
                    CHECK (source_type IN ('live_camera', 'uploaded_video')),
                status TEXT NOT NULL
                    CHECK (
                        status IN (
                            'created',
                            'processing',
                            'completed',
                            'failed',
                            'closed'
                        )
                    ),
                original_filename TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                started_at TEXT,
                ended_at TEXT,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            )
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_created_at
            ON sessions(created_at DESC)
            """
        )


def _row_to_session(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None

    session = dict(row)
    session["metadata"] = json.loads(
        session.pop("metadata_json")
    )
    return session


def create_session(
    source_type: str,
    original_filename: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create and persist a new observation session."""
    if source_type not in SESSION_SOURCE_TYPES:
        raise ValueError(
            f"Unsupported session source type: {source_type}"
        )

    if metadata is not None and not isinstance(metadata, dict):
        raise ValueError("Session metadata must be a dictionary.")

    now = utc_now()
    session_id = f"S-{uuid4().hex[:12].upper()}"

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO sessions (
                session_id,
                source_type,
                status,
                original_filename,
                created_at,
                updated_at,
                metadata_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                source_type,
                "created",
                original_filename,
                now,
                now,
                json.dumps(metadata or {}),
            ),
        )

        row = connection.execute(
            "SELECT * FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()

    return _row_to_session(row)


def get_session(session_id: str) -> dict[str, Any] | None:
    """Retrieve one session by its ID."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()

    return _row_to_session(row)


def list_sessions(limit: int = 50) -> list[dict[str, Any]]:
    """Return the most recently created sessions."""
    if not 1 <= limit <= 500:
        raise ValueError("Session limit must be between 1 and 500.")

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM sessions
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        _row_to_session(row)
        for row in rows
    ]


def update_session(
    session_id: str,
    *,
    status: str | None = None,
    started_at: str | None = None,
    ended_at: str | None = None,
    original_filename: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Update explicitly supplied session fields."""
    if status is not None and status not in SESSION_STATUSES:
        raise ValueError(f"Unsupported session status: {status}")

    if metadata is not None and not isinstance(metadata, dict):
        raise ValueError("Session metadata must be a dictionary.")

    changes: dict[str, Any] = {}

    if status is not None:
        changes["status"] = status

    if started_at is not None:
        changes["started_at"] = started_at

    if ended_at is not None:
        changes["ended_at"] = ended_at

    if original_filename is not None:
        changes["original_filename"] = original_filename

    if metadata is not None:
        changes["metadata_json"] = json.dumps(metadata)

    if not changes:
        return get_session(session_id)

    changes["updated_at"] = utc_now()

    assignments = ", ".join(
        f"{column} = ?" for column in changes
    )

    values = list(changes.values())
    values.append(session_id)

    with get_connection() as connection:
        cursor = connection.execute(
            f"""
            UPDATE sessions
            SET {assignments}
            WHERE session_id = ?
            """,
            values,
        )

        if cursor.rowcount == 0:
            return None

        row = connection.execute(
            "SELECT * FROM sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()

    return _row_to_session(row)


def delete_session(session_id: str) -> bool:
    """Delete one session record. Associated file cleanup is separate."""
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM sessions WHERE session_id = ?",
            (session_id,),
        )

    return cursor.rowcount > 0
