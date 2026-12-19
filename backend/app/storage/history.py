"""Index completed local uploads. Paths are never read from editable metadata."""
import json
import re
from contextlib import closing
from pathlib import Path

from backend.app.config import RESULTS_DIR
from backend.app.storage.session_repository import get_connection, utc_now


def initialize_history():
    with closing(get_connection()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS completed_uploads (
            job_id TEXT PRIMARY KEY,
            session_id TEXT UNIQUE NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
            metrics TEXT NOT NULL, tracked INTEGER NOT NULL
        )""")


def complete_upload(session_id, job_id, metrics, tracked):
    if not re.fullmatch("[0-9a-f]{32}", job_id):
        raise ValueError("Invalid upload ID")
    now = utc_now()
    with closing(get_connection()) as db, db:
        changed = db.execute("""UPDATE sessions SET status='completed', ended_at=?, updated_at=?
            WHERE session_id=? AND source_type='uploaded_video' AND status='processing'""",
            (now, now, session_id))
        if changed.rowcount != 1:
            raise ValueError("Upload session no longer active")
        db.execute("INSERT INTO completed_uploads VALUES(?,?,?,?)",
                   (job_id, session_id, json.dumps(metrics, allow_nan=False), int(tracked)))


def files_for(job_id, tracked):
    if not job_id or not re.fullmatch("[0-9a-f]{32}", job_id):
        return None
    root = Path(RESULTS_DIR).resolve()
    folder = root / job_id
    names = ["annotated_video.mp4", "landmarks.csv", "frame_summary.csv", "posture_timeline.csv"]
    if tracked:
        names.append("movement.json")
    paths = [folder / name for name in names]
    try:
        if any(p.resolve() != p or not p.is_file() for p in paths):
            return None
    except (OSError, RuntimeError):
        return None
    return {p.stem: str(p) for p in paths}


def restore_upload(job_id):
    with closing(get_connection()) as db:
        row = db.execute("""SELECT s.*, u.metrics, u.tracked FROM completed_uploads u
            JOIN sessions s USING(session_id) WHERE u.job_id=? AND s.status='completed'""",
            (job_id,)).fetchone()
    if not row:
        return None
    files = files_for(job_id, row["tracked"])
    if not files:
        return None
    return dict(job_id=job_id, session_id=row["session_id"], status="completed",
                original_filename=row["original_filename"] or "Recording",
                created_at=row["created_at"], updated_at=row["updated_at"],
                metrics=json.loads(row["metrics"]), files=files, error=None)


def history():
    with closing(get_connection()) as db:
        rows = db.execute("""SELECT s.*, u.job_id, u.tracked FROM sessions s
            LEFT JOIN completed_uploads u USING(session_id)
            ORDER BY s.created_at DESC, s.session_id DESC LIMIT 100""").fetchall()
    results = []
    for row in rows:
        meta = json.loads(row["metadata_json"])
        code = meta.get("shared_session_id")
        job = row["job_id"]
        ready = row["status"] == "completed" and files_for(job, row["tracked"])
        results.append(dict(session_id=row["session_id"], source_type=row["source_type"],
                            shared_session_id=code if isinstance(code, str) and code else row["session_id"],
                            original_filename=row["original_filename"], created_at=row["created_at"],
                            status=row["status"], job_id=job if ready else None,
                            missing_files=bool(job and row["status"] == "completed" and not ready)))
    return results
